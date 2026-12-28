"""Bounded real-text QA and response-writing pilot in one native backbone."""
import copy,functools,hashlib,json,random,re,time,torch,argparse,collections,os
from pathlib import Path
from torch.nn import functional as F
from try_neural_source_reader import load
from neural_span_reader import encode_question,read_source
from span_reader_curriculum import build
W=Path(__file__).resolve().parent
parser=argparse.ArgumentParser();parser.add_argument('--run-name',default='natural-qa-20261026-v2');parser.add_argument('--resume');parser.add_argument('--steps',type=int,default=400);parser.add_argument('--seconds',type=int,default=900);parser.add_argument('--train-limit',type=int,default=0);parser.add_argument('--backbone-lr',type=float,default=0.0001);parser.add_argument('--head-lr',type=float,default=0.0003);parser.add_argument('--foundation',action='store_true');args=parser.parse_args()
assert re.fullmatch(r'[a-z0-9-]+',args.run_name);R=W/args.run_name;R.mkdir(exist_ok=True)
assert not (R/'protocol.json').exists(),'Preserve completed or running pilot'
with (R/'TRAINING.lock').open('x',encoding='utf-8') as lock:lock.write(json.dumps(dict(pid=os.getpid(),run=R.name)))
torch.set_num_threads(2);torch.manual_seed(261033);rng=random.Random(261033)
parent=W/'neural-span-reader-20261026-v5/candidate.pt';model,tok=load(parent)
cp=torch.load(parent,map_location='cpu',weights_only=True);roles=build()
def readlines(split):return [json.loads(line) for line in (W/f'data/poquad-reader-20261026/{split}.jsonl').read_text(encoding='utf-8').splitlines()]
alltrain=readlines('train');sampler=random.Random(261034);natural=sampler.sample(alltrain,min(args.train_limit,len(alltrain))) if args.train_limit else alltrain;ev=random.Random(261035);dev=ev.sample(readlines('dev'),192);held=ev.sample(readlines('held'),240)
pools={'natural':natural,'roles':roles['train']}
old=json.loads((W/'direct-cross-decoder-20261023-v1/report.json').read_text(encoding='utf-8'))['outputs']['guard']
old+=[dict(prompt=r['prompt'],answer=r['target']) for r in json.loads((W/'language-value-focus-20261026-v1/teaching-after.json').read_text(encoding='utf-8'))]
old=list({(r['prompt'],r['answer']):r for r in old}.values())
def write(n,v):(R/n).write_text(json.dumps(v,ensure_ascii=False,indent=2),encoding='utf-8')
def shared_status(status,training_active,phase):
 path=W/'JOINT_DIALOGUE_ACTIVE_20261026.json'
 try:record=json.loads(path.read_text(encoding='utf-8-sig')) if path.exists() else {}
 except (OSError,ValueError):record={}
 if status=='starting' or record.get('run')==R.name:
  record.update(run=R.name,status=status,training_active=training_active,phase=phase,max_steps=args.steps,training_time_limit_seconds=args.seconds,stop_marker=str((R/'STOP').relative_to(W)),status_file=str((R/'progress.json').relative_to(W)),result_file=str((R/'result.json').relative_to(W)),production_changed=False)
  path.write_text(json.dumps(record,ensure_ascii=False,indent=2),encoding='utf-8')
def emit(value):
 text=json.dumps(value,ensure_ascii=False);print(text,flush=True)
 with (R/'progress.log').open('a',encoding='utf-8') as stream:stream.write(text+'\n')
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
def joint_read_write(rows):
 # Gold response tokens are after the question. Causal attention prevents them
 # influencing source or question representations used by the reader.
 assert not model.bidirectional,'Joint causal prefix must not see future gold tokens'
 pairs=[]
 for r in rows:
  answer=r['row'].get('generative_answer');gold=tok.encode(answer).ids+[tok.token_to_id('[EOS]')] if answer else []
  if len(r['ids'])+len(gold)>model.backbone.config['context']:gold=[]
  pairs.append((r['ids'],gold))
 n=max(len(p)+max(0,len(g)-1) for p,g in pairs);ids=torch.full((len(rows),n),tok.token_to_id('[PAD]'),dtype=torch.long);mask=torch.zeros_like(ids,dtype=torch.bool);features=torch.zeros(len(rows),n,4);prefixes=torch.tensor([len(p) for p,g in pairs])
 for i,(r,(p,g)) in enumerate(zip(rows,pairs)):
  sequence=p+g[:-1] if g else p;ids[i,:len(sequence)]=torch.tensor(sequence);mask[i,:len(p)]=torch.tensor(r['mask']);features[i,:len(p)]=torch.tensor(r['lexical'])
 h=model.backbone.encode(ids);read_losses=[]
 for i,r in enumerate(rows):
  # Slice each readout to the real prefix: neither future-token content nor
  # response length can influence convolution boundaries or absence scores.
  size=int(prefixes[i]);a,b,z=model.readout(h[i:i+1,:size],prefixes[i:i+1],mask[i:i+1,:size],lexical=features[i:i+1,:size])
  item_loss=F.binary_cross_entropy_with_logits(z,torch.tensor([float(r['label'] is None)]))
  if r['label'] is not None:item_loss+=F.cross_entropy(a,torch.tensor([r['label'][0]]))+F.cross_entropy(b,torch.tensor([r['label'][1]]))
  read_losses.append(item_loss)
 reading=torch.stack(read_losses).mean()
 writing=[]
 for i,(p,g) in enumerate(pairs):
  if g:writing.append(F.cross_entropy(model.backbone.output(h[i,len(p)-1:len(p)-1+len(g)]),torch.tensor(g)))
 source_language=[]
 for i in range(len(rows)):
  positions=torch.where(mask[i])[0]
  if len(positions):source_language.append(F.cross_entropy(model.backbone.output(h[i,positions-1]),ids[i,positions]))
 return reading,torch.stack(writing).mean() if writing else reading*0,torch.stack(source_language).mean()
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
 return dict(correct=sum(r['correct'] for r in outputs),total=len(outputs),known_correct=sum(r['correct'] for r in outputs if not r['missing']),known_total=sum(not r['missing'] for r in outputs),unknown_correct=sum(r['correct'] for r in outputs if r['missing']),unknown_total=sum(r['missing'] for r in outputs)),outputs
language_sources=list(dict.fromkeys(r['context'] for r in dev))[:64]
@torch.inference_mode()
def source_language_control():
 model.eval();total_loss=0.0;total_tokens=0
 for offset in range(0,len(language_sources),2):
  seqs=[[tok.token_to_id('[BOS]'),tok.token_to_id('[USER]')]+tok.encode(text).ids for text in language_sources[offset:offset+2]];n=max(len(s) for s in seqs);x=torch.full((len(seqs),n),tok.token_to_id('[PAD]'),dtype=torch.long)
  for i,s in enumerate(seqs):x[i,:len(s)]=torch.tensor(s)
  h=model.backbone.encode(x)
  for i,s in enumerate(seqs):
   total_loss+=float(F.cross_entropy(model.backbone.output(h[i,1:len(s)-1]),torch.tensor(s[2:]),reduction='sum'));total_tokens+=len(s)-2
 return total_loss/max(1,total_tokens)
shared_status('starting',False,'Loading real-text data and checking stable reference')
base,baseout=evaluate(dev);rolebase,roleout=evaluate(roles['dev']);role_reference={r['id'] for r in roleout if r['correct']};assert language_guard()==len(old)
baseline_source_language=source_language_control() if args.foundation else None
reference_state=copy.deepcopy(model.state_dict())
if args.resume:
 resume=(W/args.resume).resolve();assert resume.is_relative_to(W);resume_cp=torch.load(resume,map_location='cpu',weights_only=True);assert resume_cp['config']==cp['config'];assert resume_cp.get('bidirectional',False)==cp.get('bidirectional',False);assert resume_cp.get('lexical_matrix',False)==cp.get('lexical_matrix',False);assert resume_cp.get('lexicon_sha256')==cp.get('lexicon_sha256');model.load_state_dict(resume_cp['weights'])
write('protocol.json',dict(parent_sha256=hashlib.sha256(parent.read_bytes()).hexdigest(),resume=args.resume,source='https://huggingface.co/datasets/clarin-pl/poquad',source_attribution='data/poquad-20261026/ATTRIBUTION.md',available_real_training_rows=len(alltrain),pilot_real_training_rows=len(natural),development_rows=len(dev),held_rows=len(held),role_reference_count=len(role_reference),protected_language_count=len(old),max_steps=args.steps,max_training_seconds=args.seconds,shared_backbone_reading_and_writing=True,foundation_stage=args.foundation,whole_source_language_modeling=True,causal_prefix_no_gold_leak=True,all_backbone_parameters_trainable=True,no_hidden_state_cache=True,backbone_learning_rate=args.backbone_lr,head_learning_rate=args.head_lr,length_bucketed_batches=True,adaptive_rehearsal=True,selection='Improve held development source-language NLL in foundation mode, otherwise real-text QA; retain every previous role control and protected answer. This is research selection, not conversation readiness.',production_changed=False))
write('baseline.json',dict(natural_summary=base,natural_outputs=baseout,roles_summary=rolebase))
emit(dict(phase='reference_baseline',natural=base,roles=rolebase,language_retained=len(old)))
# Verify that adding future answer tokens cannot leak into reading logits.
probe=encoded('natural',next(i for i,r in enumerate(natural) if r.get('generative_answer')));p=probe['ids'];g=tok.encode(probe['row']['generative_answer']).ids
with torch.inference_mode():
 model.eval();short=model.backbone.encode(torch.tensor([p]));long=model.backbone.encode(torch.tensor([p+g]))[:,:len(p)];difference=float((short-long).abs().max());assert difference<1e-4
write('joint-prefix-preflight.json',dict(max_prefix_difference_with_future_gold=difference,causal_attention=True,reader_query_ends_before_gold=True))
heads=[p for n,p in model.named_parameters() if not n.startswith('backbone.')]
opt=torch.optim.AdamW([dict(params=model.backbone.parameters(),lr=args.backbone_lr),dict(params=heads,lr=args.head_lr)],weight_decay=0.01)
best=reference_state;bestscore=base['correct'];best_source_language=baseline_source_language;selected=0;seen=set();history=[];start=time.monotonic();role_weight=1.0;memory_weight=0.5;drastic=0;natural_queue=collections.deque();old_queue=collections.deque();completed_steps=0
def draw(queue,values,count):
 out=[]
 for _ in range(count):
  if not queue:
   values=list(values);rng.shuffle(values);queue.extend(values)
  out.append(queue.popleft())
 return out
pool_signature=hashlib.sha256(''.join(r['id'] for r in natural).encode()).hexdigest()
if args.resume:
 if resume_cp.get('pool_signature')==pool_signature:
  natural_queue.extend(resume_cp.get('natural_queue',[]));old_queue.extend(resume_cp.get('old_queue',[]));seen.update(resume_cp.get('seen_ids',[]))
  if 'python_rng' in resume_cp:rng.setstate(resume_cp['python_rng'])
  if 'torch_rng' in resume_cp:torch.set_rng_state(resume_cp['torch_rng'])
  if 'optimizer' in resume_cp:opt.load_state_dict(resume_cp['optimizer'])
  role_weight=resume_cp.get('role_weight',role_weight);memory_weight=resume_cp.get('memory_weight',memory_weight)
 else:
  # Legacy compact runs did not yet store the queue. Reconstruct its exact
  # sampling sequence, instead of presenting the first shard again.
  prior_protocol=resume.parent/'protocol.json'
  prior=json.loads(prior_protocol.read_text(encoding='utf-8')) if prior_protocol.exists() else {}
  if prior.get('length_bucketed_batches') and prior.get('pilot_real_training_rows')==len(natural):
   for _ in range(int(resume_cp.get('natural_qa_step',0))):
    previous=draw(natural_queue,range(len(natural)),2);seen.update(natural[i]['id'] for i in previous);rng.sample(range(len(roles['train'])),4);draw(old_queue,old,1)
   previous_progress=resume.parent/'progress.json'
   if previous_progress.exists():
    record=json.loads(previous_progress.read_text(encoding='utf-8'))
    if record.get('step')==resume_cp.get('natural_qa_step'):role_weight=record.get('role_rehearsal_weight',role_weight);memory_weight=record.get('language_rehearsal_weight',memory_weight)
  emit(dict(phase='resume_sampler',restored_rows_seen=len(seen),remaining_queue=len(natural_queue),optimizer_restored=False))
def save_latest(step):
 saved={**cp,'weights':model.state_dict(),'natural_qa_step':step,'optimizer':opt.state_dict(),'pool_signature':pool_signature,'natural_queue':list(natural_queue),'old_queue':list(old_queue),'seen_ids':sorted(seen),'python_rng':rng.getstate(),'torch_rng':torch.get_rng_state(),'role_weight':role_weight,'memory_weight':memory_weight}
 temp=R/'latest-training.tmp.pt';torch.save(saved,temp);temp.replace(R/'latest-training.pt')
shared_status('running',True,'Learning real source QA and writing; stable reference protected')
for step in range(1,args.steps+1):
 if (R/'STOP').exists():break
 ni=draw(natural_queue,range(len(natural)),2);ri=rng.sample(range(len(roles['train'])),4);natural_rows=[encoded('natural',i) for i in ni];role_rows=[encoded('roles',i) for i in ri];seen.update(natural[i]['id'] for i in ni)
 model.train();opt.zero_grad(set_to_none=True);reading,writing,source_language=joint_read_write(natural_rows);role_loss=qa_loss(role_rows);rehearsal=language_loss([pack_old(r) for r in draw(old_queue,old,1)])
 total=(0.2 if args.foundation else 1.0)*reading+role_weight*role_loss+memory_weight*rehearsal+(0.5 if args.foundation else 0.3)*writing+(1.0 if args.foundation else 0.3)*source_language;total.backward();torch.nn.utils.clip_grad_norm_(model.parameters(),1.0);opt.step();completed_steps=step
 if step%10==0:emit(dict(phase='training',step=step,reading_loss=float(reading.detach()),writing_loss=float(writing.detach()),source_language_loss=float(source_language.detach()),old_language_loss=float(rehearsal.detach()),role_loss=float(role_loss.detach()),seconds=round(time.monotonic()-start,1)))
 timed=time.monotonic()-start>=args.seconds
 if step%40==0 or timed:
  summary,outputs=evaluate(dev);rs,ro=evaluate(roles['dev']);retained=sum(r['correct'] for r in ro if r['id'] in role_reference);language=language_guard();qualified=retained==len(role_reference) and language==len(old)
  if retained<len(role_reference):role_weight=min(8.0,role_weight*1.4)
  if language<len(old):memory_weight=min(8.0,memory_weight*2)
  source_control=source_language_control() if args.foundation else None
  improvement=(source_control<best_source_language-0.0001 if args.foundation else summary['correct']>bestscore and summary['known_correct']>base['known_correct']) and qualified
  decision='POPRAWA - zachowano poprzednie umiejetnosci' if improvement else 'POGORSZENIE - zwiekszam powtorki, nie podmieniam modelu' if not qualified else 'BEZ POTWIERDZONEJ POPRAWY - dalszy trening'
  record=dict(step=step,**summary,source_language_control=source_control,foundation_stage=args.foundation,prior_roles_retained=retained,prior_roles_total=len(role_reference),language_retained=language,language_total=len(old),qualified=qualified,decision=decision,unique_real_rows_seen=len(seen),role_rehearsal_weight=role_weight,language_rehearsal_weight=memory_weight);history.append(record);write('progress.json',record);write('latest-natural-dev.json',outputs)
  if improvement:
   bestscore=summary['correct'];best_source_language=source_control if args.foundation else best_source_language;selected=step;best=copy.deepcopy(model.state_dict());temp=R/'candidate.tmp.pt';torch.save({**cp,'weights':best,'natural_qa_step':step},temp);temp.replace(R/'candidate.pt')
  emit(record)
  if retained<0.8*len(role_reference) or language<0.8*len(old):
   drastic+=1;model.load_state_dict(best);opt.state.clear()
   for group in opt.param_groups:group['lr']*=0.5
   emit(dict(phase='regression_rollback',count=drastic,learning_rates=[g['lr'] for g in opt.param_groups]))
   if drastic>=3:save_latest(step);break
  save_latest(step)
 if timed:break
step=completed_steps;save_latest(step);shared_status('evaluating',False,'Updates finished; checking complete replies and held texts')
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
result=dict(selected_step=selected,steps=step,foundation_stage=args.foundation,baseline_source_language=baseline_source_language,best_source_language=best_source_language,baseline_natural_dev=base,best_natural_dev_correct=bestscore,held=summary,roles_retained=sum(r['correct'] for r in role_outputs if r['id'] in role_reference),roles_required=len(role_reference),protected_generation_correct=sum(r['exact'] for r in protected),protected_total=len(protected),unique_real_rows_seen=len(seen),history=history,production_changed=False,checkpoint_sha256=hashlib.sha256((R/'candidate.pt').read_bytes()).hexdigest());write('result.json',result);emit(result)
shared_status('completed',False,'Training finished; see result file for accepted weights and retention')
