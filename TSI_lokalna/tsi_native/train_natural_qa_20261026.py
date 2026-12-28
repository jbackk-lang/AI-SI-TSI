"""Bounded real-text QA and response-writing pilot in one native backbone."""
import copy,functools,hashlib,json,random,re,time,torch
from pathlib import Path
from torch.nn import functional as F
from try_neural_source_reader import load
from neural_span_reader import encode_question,read_source
from span_reader_curriculum import build
W=Path(__file__).resolve().parent;R=W/'natural-qa-20261026-v1';R.mkdir(exist_ok=True)
assert not (R/'protocol.json').exists(),'Preserve completed or running pilot'
torch.set_num_threads(2);torch.manual_seed(261033);rng=random.Random(261033)
parent=W/'neural-span-reader-20261026-v5/candidate.pt';model,tok=load(parent)
cp=torch.load(parent,map_location='cpu',weights_only=True);roles=build()
def readlines(split):return [json.loads(line) for line in (W/f'data/poquad-reader-20261026/{split}.jsonl').read_text(encoding='utf-8').splitlines()]
alltrain=readlines('train');sampler=random.Random(261034);natural=sampler.sample(alltrain,min(2048,len(alltrain)));dev=sampler.sample(readlines('dev'),192);held=sampler.sample(readlines('held'),240)
pools={'natural':natural,'roles':roles['train']}
old=json.loads((W/'direct-cross-decoder-20261023-v1/report.json').read_text(encoding='utf-8'))['outputs']['guard']
old+=[dict(prompt=r['prompt'],answer=r['target']) for r in json.loads((W/'language-value-focus-20261026-v1/teaching-after.json').read_text(encoding='utf-8'))]
old=list({(r['prompt'],r['answer']):r for r in old}.values())
def write(n,v):(R/n).write_text(json.dumps(v,ensure_ascii=False,indent=2),encoding='utf-8')
def norm(text):return ' '.join(re.findall(r'\w+',text.casefold(),re.UNICODE))
def correct(row,reply):
 if row['missing']:return reply['status']=='unknown'
 refs=row.get('answer_references') or [row['answer']]
 return reply['status']=='answered' and any(norm(reply['answer'])==norm(ref) for ref in refs)
@functools.lru_cache(maxsize=512)
def encoded(group,index):
 row=pools[group][index];e=encode_question(tok,row['context'],row['question'],row['answer_span'],with_lexical=True,lemma_matrix=model.lemma_matrix)
 if e['label'] is not None:
  a,b=e['label'];assert row['context'][e['source_offsets'][a-2][0]:e['source_offsets'][b-2][1]].strip()==row['answer']
 return {**e,'row':row}
def collate(rows):
 sizes=torch.tensor([len(r['ids']) for r in rows]);n=int(sizes.max());ids=torch.full((len(rows),n),tok.token_to_id('[PAD]'),dtype=torch.long);mask=torch.zeros_like(ids,dtype=torch.bool);features=torch.zeros(len(rows),n,4)
 for i,r in enumerate(rows):
  k=len(r['ids']);ids[i,:k]=torch.tensor(r['ids']);mask[i,:k]=torch.tensor(r['mask']);features[i,:k]=torch.tensor(r['lexical'])
 return ids,sizes,mask,features
def qa_loss(rows):
 ids,sizes,mask,features=collate(rows);a,b,z=model(ids,sizes,mask,lexical=features);loss=F.binary_cross_entropy_with_logits(z,torch.tensor([float(r['label'] is None) for r in rows]))
 present=[i for i,r in enumerate(rows) if r['label'] is not None]
 if present:
  gold=torch.tensor([rows[i]['label'] for i in present]);loss+=F.cross_entropy(a[present],gold[:,0])+F.cross_entropy(b[present],gold[:,1])
 return loss
def pack_old(row):return ([tok.token_to_id('[BOS]'),tok.token_to_id('[USER]')]+tok.encode(row['prompt']).ids+[tok.token_to_id('[ASSISTANT]')],tok.encode(row['answer']).ids+[tok.token_to_id('[EOS]')])
def language_batch(pairs):
 n=max(len(p)+len(g)-1 for p,g in pairs);ids=torch.full((len(pairs),n),tok.token_to_id('[PAD]'),dtype=torch.long);targets=torch.full_like(ids,-100)
 for i,(p,g) in enumerate(pairs):
  assert len(p)+len(g)<=model.backbone.config['context']
  ids[i,:len(p)+len(g)-1]=torch.tensor(p+g[:-1]);targets[i,len(p)-1:len(p)-1+len(g)]=torch.tensor(g)
 return ids,targets
def language_loss(pairs):
 ids,targets=language_batch(pairs);return F.cross_entropy(model.backbone(ids).reshape(-1,model.backbone.config['vocab']),targets.reshape(-1),ignore_index=-100)
@torch.inference_mode()
def language_guard():
 model.eval();passed=[]
 for offset in range(0,len(old),4):
  rows=old[offset:offset+4];ids,target=language_batch([pack_old(r) for r in rows]);pred=model.backbone(ids).argmax(-1)
  for i,r in enumerate(rows):passed.append(bool(((pred[i]==target[i])|(target[i]==-100)).all()))
 return sum(passed)
def evaluate(rows):
 model.eval();outputs=[]
 for row in rows:
  reply=read_source(model,tok,row['context'],row['question']);outputs.append({**row,**reply,'expected_answer':row['answer'],'correct':correct(row,reply)})
 return dict(correct=sum(r['correct'] for r in outputs),total=len(outputs)),outputs
base,baseout=evaluate(dev);rolebase,roleout=evaluate(roles['dev']);role_reference={r['id'] for r in roleout if r['correct']};assert language_guard()==len(old)
write('protocol.json',dict(parent_sha256=hashlib.sha256(parent.read_bytes()).hexdigest(),source='https://huggingface.co/datasets/clarin-pl/poquad',source_attribution='data/poquad-20261026/ATTRIBUTION.md',available_real_training_rows=len(alltrain),pilot_real_training_rows=len(natural),development_rows=len(dev),held_rows=len(held),role_reference_count=len(role_reference),protected_language_count=len(old),max_steps=160,max_training_seconds=480,shared_backbone_reading_and_writing=True,all_backbone_parameters_trainable=True,no_hidden_state_cache=True,selection='Improve real-text development QA while retaining every previously correct role control and every protected answer; otherwise keep parent',production_changed=False))
write('baseline.json',dict(natural_summary=base,natural_outputs=baseout,roles_summary=rolebase))
print(json.dumps(dict(phase='baseline',natural=base,roles=rolebase,language_retained=len(old))),flush=True)
heads=[p for n,p in model.named_parameters() if not n.startswith('backbone.')]
opt=torch.optim.AdamW([dict(params=model.backbone.parameters(),lr=0.00002),dict(params=heads,lr=0.0003)],weight_decay=0.01)
best=copy.deepcopy(model.state_dict());bestscore=base['correct'];selected=0;seen=set();history=[];start=time.monotonic()
for step in range(1,161):
 if (R/'STOP').exists():break
 ni=rng.sample(range(len(natural)),8);ri=rng.sample(range(len(roles['train'])),4);rows=[encoded('natural',i) for i in ni]+[encoded('roles',i) for i in ri];seen.update(natural[i]['id'] for i in ni)
 model.train();opt.zero_grad(set_to_none=True);reading=qa_loss(rows);rehearsal=language_loss([pack_old(r) for r in rng.sample(old,2)])
 writing_pairs=[]
 for row in rows[:8]:
  text=row['row'].get('generative_answer')
  if text:
   gold=tok.encode(text).ids+[tok.token_to_id('[EOS]')]
   if len(row['ids'])+len(gold)<=model.backbone.config['context']:writing_pairs.append((row['ids'],gold))
 writing=language_loss(writing_pairs[:2]) if writing_pairs else reading*0
 total=reading+0.5*rehearsal+0.3*writing;total.backward();torch.nn.utils.clip_grad_norm_(model.parameters(),1.0);opt.step()
 if step%10==0:print(json.dumps(dict(phase='training',step=step,reading_loss=float(reading.detach()),writing_loss=float(writing.detach()),old_language_loss=float(rehearsal.detach()),seconds=round(time.monotonic()-start,1))),flush=True)
 timed=time.monotonic()-start>=480
 if step%40==0 or timed:
  summary,outputs=evaluate(dev);rs,ro=evaluate(roles['dev']);retained=sum(r['correct'] for r in ro if r['id'] in role_reference);language=language_guard();qualified=retained==len(role_reference) and language==len(old)
  record=dict(step=step,**summary,prior_roles_retained=retained,prior_roles_total=len(role_reference),language_retained=language,language_total=len(old),qualified=qualified,unique_real_rows_seen=len(seen));history.append(record);write('progress.json',record);write('latest-natural-dev.json',outputs)
  if summary['correct']>bestscore and qualified:bestscore=summary['correct'];selected=step;best=copy.deepcopy(model.state_dict())
  saved={**cp,'weights':model.state_dict(),'natural_qa_step':step};torch.save(saved,R/f'step-{step}.pt')
  print(json.dumps(record),flush=True)
 if timed:break
model.load_state_dict(best);cp['weights']=model.state_dict();cp['natural_qa_step']=selected;torch.save(cp,R/'candidate.pt')
summary,outputs=evaluate(held);write('held.json',dict(summary=summary,outputs=outputs))
role_summary,role_outputs=evaluate(roles['dev']);write('role-control.json',dict(summary=role_summary,outputs=role_outputs))
protected=[]
for row in old:
 prefix,gold=pack_old(row);ids=list(prefix);out=[];ended=False
 with torch.inference_mode():
  for _ in range(min(160,model.backbone.config['context']-len(ids))):
   t=int(model.backbone(torch.tensor([ids]))[0,-1].argmax())
   if t==tok.token_to_id('[EOS]'):ended=True;break
   ids.append(t);out.append(t)
 text=tok.decode(out);protected.append(dict(prompt=row['prompt'],expected=row['answer'],generated=text,exact=ended and text==row['answer']))
write('protected-generation.json',protected)
result=dict(selected_step=selected,steps=step,baseline_natural_dev=base,best_natural_dev_correct=bestscore,held=summary,roles_retained=sum(r['correct'] for r in role_outputs if r['id'] in role_reference),roles_required=len(role_reference),protected_generation_correct=sum(r['exact'] for r in protected),protected_total=len(protected),unique_real_rows_seen=len(seen),history=history,production_changed=False,checkpoint_sha256=hashlib.sha256((R/'candidate.pt').read_bytes()).hexdigest());write('result.json',result);print(json.dumps(result),flush=True)
