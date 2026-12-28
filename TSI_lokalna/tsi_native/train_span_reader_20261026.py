"""Train a learned source pointer in the existing native TSI backbone."""
import copy,hashlib,json,random,time,sys,argparse,re
from pathlib import Path
import torch
from torch.nn import functional as F
from tokenizers import Tokenizer
from native_generator import Generator
from neural_span_reader import NeuralSpanReader,encode_question,read_source
from span_reader_curriculum import build,NAMES
W=Path(__file__).resolve().parent
parser=argparse.ArgumentParser();parser.add_argument('--bidirectional',action='store_true');parser.add_argument('--lexical-matrix',action='store_true');parser.add_argument('--resume');parser.add_argument('--run-name');parser.add_argument('--backbone-lr',type=float,default=0.00002);parser.add_argument('--seconds',type=int,default=420);parser.add_argument('--seed',type=int,default=261028);args=parser.parse_args()
BIDIRECTIONAL=args.bidirectional
name=args.run_name or ('neural-span-reader-20261026-v3' if BIDIRECTIONAL else 'neural-span-reader-20261026-v2')
assert re.fullmatch(r'[a-z0-9-]+',name)
R=W/name;R.mkdir(exist_ok=True)
assert not (R/'protocol.json').exists(),'Preserve previous run'
torch.set_num_threads(2);torch.manual_seed(args.seed);rng=random.Random(args.seed)
parent=(W/(args.resume or 'language-value-focus-20261026-v1/candidate.pt')).resolve();assert parent.is_relative_to(W)
cp=torch.load(parent,map_location='cpu',weights_only=True)
backbone=Generator(**cp['config'])
if cp['format']=='tsi_native_span_reader_v1':
 BIDIRECTIONAL=cp.get('bidirectional',False);model=NeuralSpanReader(backbone,bidirectional=BIDIRECTIONAL,lexical_matrix=args.lexical_matrix or cp.get('lexical_matrix',False))
 loaded=model.load_state_dict(cp['weights'],strict=False)
 assert not loaded.unexpected_keys and all(k.startswith('lexical_') for k in loaded.missing_keys)
else:
 backbone.load_state_dict(cp['weights']);model=NeuralSpanReader(backbone,bidirectional=BIDIRECTIONAL,lexical_matrix=args.lexical_matrix)
tok=Tokenizer.from_str(cp['tokenizer_json']);pad=tok.token_to_id('[PAD]')
data=build();encoded={k:[{**encode_question(tok,r['context'],r['question'],r['answer_span'],with_lexical=model.lexical_matrix), 'row':r} for r in v] for k,v in data.items()}
for rows in encoded.values():
 for item in rows:
  if item['label'] is not None:
   a,b=item['label'];offsets=item['source_offsets'];reconstructed=item['context'][offsets[a-2][0]:offsets[b-2][1]].strip()
   assert reconstructed==item['row']['answer'], 'Gold answer cannot be reconstructed from source token boundaries'
old=json.loads((W/'direct-cross-decoder-20261023-v1/report.json').read_text(encoding='utf-8'))['outputs']['guard']
if args.resume:
 additions=json.loads((W/'language-value-focus-20261026-v1/teaching-after.json').read_text(encoding='utf-8'))
 old+=[dict(prompt=r['prompt'],answer=r['target']) for r in additions]
 old=list({(r['prompt'],r['answer']):r for r in old}.values())
def write(n,v):(R/n).write_text(json.dumps(v,ensure_ascii=False,indent=2),encoding='utf-8')
write('data.json',data);write('protocol.json',dict(parent_checkpoint=str(parent.relative_to(W)),parent_sha256=hashlib.sha256(parent.read_bytes()).hexdigest(),train_rows=len(data['train']),dev_rows=len(data['dev']),held_rows=len(data['held']),entity_partitions=NAMES,architecture='Learned source-span and absence heads directly on the same native backbone; no second encoder, no semantic runtime rules',bidirectional_reading=BIDIRECTIONAL,lexical_alignment_matrix=model.lexical_matrix,causal_language_replay=True,protected_rows=len(old),all_backbone_parameters_trainable=True,backbone_lr=args.backbone_lr,reader_head_lr=0.001,max_steps=320,max_training_seconds=args.seconds,selection='Development span correctness only; held-out entities used once after selection; recurrent benchmark comparisons are diagnostic, not fresh independent tests',production_changed=False))
def batch(rows):
 lengths=torch.tensor([len(r['ids']) for r in rows]);n=int(lengths.max());ids=torch.full((len(rows),n),pad,dtype=torch.long);mask=torch.zeros_like(ids,dtype=torch.bool)
 for i,r in enumerate(rows):ids[i,:len(r['ids'])]=torch.tensor(r['ids']);mask[i,:len(r['mask'])]=torch.tensor(r['mask'])
 lexical=torch.zeros(len(rows),n,4) if model.lexical_matrix else None
 if lexical is not None:
  for i,r in enumerate(rows):lexical[i,:len(r['ids'])]=torch.tensor(r['lexical'])
 return ids,lengths,mask,lexical
def objective(rows):
 ids,lengths,mask,lexical=batch(rows);a,b,n=model(ids,lengths,mask,lexical=lexical);missing=torch.tensor([float(r['label'] is None) for r in rows]);loss=F.binary_cross_entropy_with_logits(n,missing)
 present=[i for i,r in enumerate(rows) if r['label'] is not None]
 if present:
  gold=torch.tensor([rows[i]['label'] for i in present]);loss+=F.cross_entropy(a[present],gold[:,0])+F.cross_entropy(b[present],gold[:,1])
 return loss
def replay(rows):
 sequences=[];targets=[]
 for r in rows:
  p=[tok.token_to_id('[BOS]'),tok.token_to_id('[USER]')]+tok.encode(r['prompt']).ids+[tok.token_to_id('[ASSISTANT]')];g=tok.encode(r['answer']).ids+[tok.token_to_id('[EOS]')];sequences.append(p+g[:-1]);targets.append([-100]*(len(p)-1)+g)
 n=max(map(len,sequences));x=torch.full((len(rows),n),pad,dtype=torch.long);y=torch.full_like(x,-100)
 for i,(s,t) in enumerate(zip(sequences,targets)):x[i,:len(s)]=torch.tensor(s);y[i,:len(t)]=torch.tensor(t)
 return F.cross_entropy(backbone(x).reshape(-1,backbone.config['vocab']),y.reshape(-1),ignore_index=-100)
@torch.inference_mode()
def evaluate(rows):
 model.eval();out=[]
 for r in rows:
  a=read_source(model,tok,r['context'],r['question']);correct=(a['status']=='unknown') if r['missing'] else (a['status']=='answered' and a['source_span']==r['answer_span'])
  out.append({**r,**a,'expected_answer':r['answer'],'correct':correct})
 return dict(correct=sum(r['correct'] for r in out),total=len(out),known_correct=sum(r['correct'] for r in out if not r['missing']),known_total=sum(not r['missing'] for r in out),unknown_correct=sum(r['correct'] for r in out if r['missing']),unknown_total=sum(r['missing'] for r in out)),out
base,baseout=evaluate(data['dev']);write('baseline.json',dict(summary=base,outputs=baseout));print(json.dumps(dict(phase='baseline',**base)),flush=True)
heads=[p for n,p in model.named_parameters() if not n.startswith('backbone.')]
opt=torch.optim.AdamW([dict(params=backbone.parameters(),lr=args.backbone_lr),dict(params=heads,lr=0.001)],weight_decay=0.01)
best=copy.deepcopy(model.state_dict());bestscore=base['correct'];selected=0;history=[];seen=set();start=time.monotonic()
for step in range(1,321):
 if (R/'STOP').exists():break
 rows=rng.sample(encoded['train'],12);seen.update(r['row']['id'] for r in rows);model.train();opt.zero_grad(set_to_none=True);primary=objective(rows);retention=replay(rng.sample(old,2));loss=primary+0.5*retention;loss.backward();torch.nn.utils.clip_grad_norm_(model.parameters(),1.0);opt.step()
 if step%10==0:print(json.dumps(dict(phase='training',step=step,reader_loss=float(primary.detach()),replay_loss=float(retention.detach()),seconds=round(time.monotonic()-start,1))),flush=True)
 timed=time.monotonic()-start>=args.seconds
 if step%40==0 or timed:
  summary,out=evaluate(data['dev']);record=dict(step=step,**summary,unique_training_rows_seen=len(seen));history.append(record);write('progress.json',record);write('latest-dev.json',out)
  if summary['correct']>bestscore:
   bestscore=summary['correct'];selected=step;best=copy.deepcopy(model.state_dict());torch.save(dict(format='tsi_native_span_reader_v1',config=backbone.config,tokenizer_json=tok.to_str(),weights=best,selected_step=selected,bidirectional=BIDIRECTIONAL,lexical_matrix=model.lexical_matrix),R/'candidate.pt')
  print(json.dumps(record),flush=True)
 if timed:break
model.load_state_dict(best);model.eval()
held,outputs=evaluate(data['held']);write('held.json',dict(summary=held,outputs=outputs))
protected=[]
for r in old:
 ids=[tok.token_to_id('[BOS]'),tok.token_to_id('[USER]')]+tok.encode(r['prompt']).ids+[tok.token_to_id('[ASSISTANT]')];out=[];ended=False
 with torch.inference_mode():
  for _ in range(min(160,backbone.config['context']-len(ids))):
   t=int(backbone(torch.tensor([ids]))[0,-1].argmax())
   if t==tok.token_to_id('[EOS]'):ended=True;break
   ids.append(t);out.append(t)
 answer=tok.decode(out);protected.append(dict(prompt=r['prompt'],target=r['answer'],generated=answer,ended_with_eos=ended,exact=ended and answer==r['answer']))
write('protected.json',protected)
torch.save(dict(format='tsi_native_span_reader_v1',config=backbone.config,tokenizer_json=tok.to_str(),weights=model.state_dict(),selected_step=selected,bidirectional=BIDIRECTIONAL,lexical_matrix=model.lexical_matrix),R/'candidate.pt')
result=dict(selected_step=selected,steps=step,baseline_dev=base,best_dev_correct=bestscore,held=held,protected_correct=sum(r['exact'] for r in protected),protected_total=len(protected),unique_training_rows_seen=len(seen),history=history,production_changed=False,checkpoint_sha256=hashlib.sha256((R/'candidate.pt').read_bytes()).hexdigest());write('result.json',result);print(json.dumps(result),flush=True)
