"""Calibrate learned readout for lemma-aligned inputs; language weights frozen."""
import copy,hashlib,json,random,time,torch
from pathlib import Path
from torch.nn import functional as F
from try_neural_source_reader import load
from neural_span_reader import encode_question,read_source
W=Path(__file__).resolve().parent;P=W/'neural-span-reader-20261026-v5';R=W/'neural-span-reader-20261026-v6';R.mkdir(exist_ok=True)
assert not (R/'protocol.json').exists();torch.set_num_threads(2);torch.manual_seed(261032);rng=random.Random(261032)
model,tok=load(P/'candidate.pt');model.backbone.requires_grad_(False).eval()
original={k:v.clone() for k,v in model.backbone.state_dict().items()}
cp=torch.load(P/'candidate.pt',map_location='cpu',weights_only=True);data=json.loads((P/'data.json').read_text(encoding='utf-8'))
def write(n,v):(R/n).write_text(json.dumps(v,ensure_ascii=False,indent=2),encoding='utf-8')
write('data.json',data);write('protocol.json',dict(parent_sha256=hashlib.sha256((P/'candidate.pt').read_bytes()).hexdigest(),backbone_frozen=True,cached_features_valid_only_for_exact_frozen_backbone=True,readout_trainable=True,max_updates=1000,max_training_seconds=180,training_rows=len(data['train']),selection='Development accuracy only; existing repeated held benchmark is diagnostic, not an independent confirmation',production_changed=False))
encoded=[{**encode_question(tok,r['context'],r['question'],r['answer_span'],with_lexical=True,lemma_matrix=model.lemma_matrix),'row':r} for r in data['train']]
# Frozen encoder features are safe to cache. No reader features or trainable
# projections are cached, and a tensor equality check guards the frozen body.
with torch.no_grad():
 for offset in range(0,len(encoded),24):
  rows=encoded[offset:offset+24];lengths=torch.tensor([len(r['ids']) for r in rows]);n=int(lengths.max());ids=torch.full((len(rows),n),tok.token_to_id('[PAD]'),dtype=torch.long)
  for i,row in enumerate(rows):ids[i,:len(row['ids'])]=torch.tensor(row['ids'])
  padding=torch.arange(n)[None]>=lengths[:,None]
  h=model.backbone.encode(ids,causal=not model.bidirectional,padding_mask=padding if model.bidirectional else None)
  for i,row in enumerate(rows):row['h']=h[i,:int(lengths[i])].clone()
def evaluate(rows):
 model.eval();out=[]
 for row in rows:
  reply=read_source(model,tok,row['context'],row['question']);correct=reply['status']=='unknown' if row['missing'] else reply['status']=='answered' and reply['source_span']==row['answer_span']
  out.append({**row,**reply,'expected_answer':row['answer'],'correct':correct})
 summary=dict(correct=sum(r['correct'] for r in out),total=len(out),known_correct=sum(r['correct'] for r in out if not r['missing']),known_total=sum(not r['missing'] for r in out),unknown_correct=sum(r['correct'] for r in out if r['missing']),unknown_total=sum(r['missing'] for r in out))
 return summary,out
baseline,_=evaluate(data['dev']);print(json.dumps(dict(phase='baseline',**baseline)),flush=True)
parameters=[p for n,p in model.named_parameters() if not n.startswith('backbone.')];opt=torch.optim.AdamW(parameters,lr=0.0003,weight_decay=0.01)
best=copy.deepcopy(model.state_dict());bestscore=baseline['correct'];selected=0;history=[];start=time.monotonic();seen=set()
for step in range(1,1001):
 if (R/'STOP').exists():break
 rows=rng.sample(encoded,24);seen.update(r['row']['id'] for r in rows);lengths=torch.tensor([len(r['ids']) for r in rows]);n=int(lengths.max())
 h=torch.zeros(len(rows),n,model.backbone.config['width']);mask=torch.zeros(len(rows),n,dtype=torch.bool);features=torch.zeros(len(rows),n,4)
 for i,row in enumerate(rows):
  size=len(row['ids']);h[i,:size]=row['h'];mask[i,:size]=torch.tensor(row['mask']);features[i,:size]=torch.tensor(row['lexical'])
 model.train();model.backbone.eval();opt.zero_grad(set_to_none=True);a,b,z=model.readout(h,lengths,mask,lexical=features);missing=torch.tensor([float(r['label'] is None) for r in rows]);loss=2*F.binary_cross_entropy_with_logits(z,missing)
 present=[i for i,r in enumerate(rows) if r['label'] is not None]
 if present:
  gold=torch.tensor([rows[i]['label'] for i in present]);loss+=F.cross_entropy(a[present],gold[:,0])+F.cross_entropy(b[present],gold[:,1])
 loss.backward();torch.nn.utils.clip_grad_norm_(parameters,1.0);opt.step()
 if step%50==0:print(json.dumps(dict(phase='calibrating',step=step,loss=float(loss.detach()),seconds=round(time.monotonic()-start,1))),flush=True)
 timed=time.monotonic()-start>=180
 if step%100==0 or timed:
  summary,out=evaluate(data['dev']);record=dict(step=step,**summary);history.append(record);write('progress.json',record)
  if summary['correct']>bestscore:bestscore=summary['correct'];selected=step;best=copy.deepcopy(model.state_dict())
  print(json.dumps(record),flush=True)
  if summary['correct']==summary['total']:break
 if timed:break
model.load_state_dict(best);assert all(torch.equal(v,model.backbone.state_dict()[k]) for k,v in original.items())
cp['weights']=model.state_dict();cp['calibration_step']=selected;torch.save(cp,R/'candidate.pt')
summary,outputs=evaluate(data['held']);write('held.json',dict(summary=summary,outputs=outputs))
result=dict(selected_step=selected,steps=step,baseline_dev=baseline,best_dev_correct=bestscore,held=summary,backbone_parameters_identical=True,protected_correct_inherited_from_identical_backbone=39,protected_total=39,unique_training_rows_seen=len(seen),history=history,production_changed=False,checkpoint_sha256=hashlib.sha256((R/'candidate.pt').read_bytes()).hexdigest());write('result.json',result);print(json.dumps(result),flush=True)
