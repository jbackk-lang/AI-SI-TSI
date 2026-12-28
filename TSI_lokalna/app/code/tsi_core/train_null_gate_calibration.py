from pathlib import Path
import copy,json,random,torch
from torch.nn import functional as F
from tsi import TSI
from network import collate
ROOT=Path(__file__).parent;STORE=ROOT/'artifacts/null_gate_calibration';STORE.mkdir(exist_ok=True)
torch.set_num_threads(1);torch.manual_seed(729184)
source=ROOT/'artifacts/best/near_absence_175.pt'
cp=torch.load(source,weights_only=True,map_location='cpu');model=TSI(source).model;model.max_facts=8
teacher=copy.deepcopy(model).eval()
for p in teacher.parameters():p.requires_grad_(False)
for parameter in model.parameters():parameter.requires_grad_(False)
model.null_similarity.requires_grad_(True);model.log_scale.requires_grad_(True)
optimizer=torch.optim.AdamW([model.null_similarity,model.log_scale],lr=.001,weight_decay=0)
r=random.Random(72619483);abc='abcdefghijklmnopqrstuvwxyzABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789'
seen=set(json.loads((ROOT/'artifacts/near_absence_consolidation/training_names_seen.json').read_text()));tests=[];blocked=set()
for name in ['holdout_frozen.json','independent_frozen.json','readiness_frozen.json','multifact_final_frozen.json','consolidation_fresh_frozen.json']:
 rows=json.loads((ROOT/'artifacts'/name).read_text());tests+=rows
 for row in rows:blocked.add(row['query']);blocked.update(n for n,v in row['facts'])
def word(length):
 while True:
  n=''.join(r.choices(abc,k=length))
  if n not in blocked:seen.add(n);return n
def evaluate():
 model.eval();out=[]
 with torch.no_grad():
  for i in range(0,len(tests),64):out+=model(*collate(tests[i:i+64]))[0].argmax(-1).tolist()
 return out
baseline=evaluate();goldtest=[row['target'] for row in tests];report=dict(state='running',source=str(source),seed=72619483,method='Frozen encoder/value/decision; only learned null_similarity and log_scale; new two-parameter optimizer; near-positive/absent all positions',checks=[])
if list(STORE.glob('step_*.pt')):raise RuntimeError('Existing run: inspect before resuming, do not overwrite')
contract=dict(cp['contract']);contract['max_facts']=8
for step in range(1,101):
 rows=[]
 for j in range(8):
  count=[2,3,4,6,8][(step+j)%5];length=r.choice([2,4,8,12]);names=[]
  while len(names)<count:
   n=word(length)
   if n not in names:names.append(n)
  if j%2==0:
   a=names[0]
   while True:
    k=r.randrange(length);b=a[:k]+r.choice([c for c in abc if c!=a[k]])+a[k+1:]
    if b not in names and b not in blocked:seen.add(b);names[1]=b;break
  facts=[(n,r.randrange(3)) for n in names]
  while True:
   a=names[0];k=r.randrange(length);q=a[:k]+r.choice([c for c in abc if c!=a[k]])+a[k+1:]
   if q not in names and q not in blocked:seen.add(q);break
  for order in [facts,list(reversed(facts))]:
   for query in [names[0],names[-1],q]:
    address=next((i for i,(n,v) in enumerate(order) if n==query),count)
    rows.append(dict(facts=order,query=query,target=order[address][1] if address<count else 2,address=address))
 model.train();inputs=collate(rows);gold=torch.tensor([row['target'] for row in rows]);address=torch.tensor([row['address'] if row['address']<len(row['facts']) else inputs[1].shape[1] for row in rows])
 optimizer.zero_grad();z,scores,_=model(*inputs);loss=F.cross_entropy(z,gold)+.5*F.cross_entropy(scores,address)
 with torch.no_grad():tz=teacher(*inputs)[0];correct=tz.argmax(-1)==gold
 if correct.any():loss+=F.kl_div(F.log_softmax(z[correct],-1),F.softmax(tz[correct],-1),reduction='batchmean')
 if not torch.isfinite(loss):raise RuntimeError('Nonfinite loss: stopping before weight update')
 loss.backward()
 if any(p.grad is not None and not torch.isfinite(p.grad).all() for p in model.parameters()):raise RuntimeError('Nonfinite gradient: stopping before weight update')
 torch.nn.utils.clip_grad_norm_(model.parameters(),1);optimizer.step()
 if any(not torch.isfinite(p).all() for p in model.parameters()):raise RuntimeError('Nonfinite parameter: never deploy')
 spec=dict(cp['spec']);spec['max_facts']=8
 destination=STORE/f'step_{step}.pt';tmp=destination.with_suffix('.tmp')
 torch.save(dict(weights=model.state_dict(),optimizer=optimizer.state_dict(),spec=spec,contract=contract,rng=r.getstate(),torch_rng=torch.get_rng_state(),step=step,source=str(source),trainable_parameters=['null_similarity','log_scale']),tmp);tmp.replace(destination)
 if step%25==0:
  pred=evaluate();entry=dict(null_similarity=float(model.null_similarity.detach()),scale=float(model.log_scale.detach().exp()),step=step,correct=sum(p==y for p,y in zip(pred,goldtest)),n=len(tests),lost=sum(b==y and p!=y for b,p,y in zip(baseline,pred,goldtest)),loss=float(loss.detach()));report['checks'].append(entry);print(entry,flush=True)
  (ROOT.parents[1]/'outputs/TSI_KALIBRACJA_BRAKU.json').write_text(json.dumps(report,indent=2),encoding='utf-8')
report['state']='completed_requires_fresh_validation';(STORE/'training_names_seen.json').write_text(json.dumps(sorted(seen)),encoding='utf-8')
(ROOT.parents[1]/'outputs/TSI_KALIBRACJA_BRAKU.json').write_text(json.dumps(report,indent=2),encoding='utf-8')
