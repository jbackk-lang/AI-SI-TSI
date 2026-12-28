from pathlib import Path
import json,random,torch
from tsi import TSI
from network import collate
ROOT=Path(__file__).parent
torch.set_num_threads(1)
engine=TSI(ROOT/'artifacts/multifact_absence_finite/step_100.pt')
model=engine.model
# Capacity extension is an isolated inference probe, not a deployed contract.
model.max_facts=8
blocked=set(json.loads((ROOT/'artifacts/multifact_absence_finite/training_names_seen.json').read_text()))
for filename in ['holdout_frozen.json','independent_frozen.json','readiness_frozen.json']:
 for row in json.loads((ROOT/'artifacts'/filename).read_text()):
  blocked.add(row['query']);blocked.update(n for n,v in row['facts'])
r=random.Random(49271835);rows=[];used=set()
abc='abcdefghijklmnopqrstuvwxyzABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789'
def fresh(length):
 while True:
  n=''.join(r.choices(abc,k=length))
  if n not in blocked and n not in used:used.add(n);return n
for count in [2,3,4,6,8]:
 for length in [2,4,8,12]:
  for case in range(12):
   names=[fresh(length) for _ in range(count)]
   if case%2==0:
    a=names[0]
    while True:
     j=r.randrange(length);b=a[:j]+r.choice([c for c in abc if c!=a[j]])+a[j+1:]
     if b not in blocked and b not in used:break
    names[1]=b;used.add(b)
   facts=[(n,r.randrange(3)) for n in names]
   for order in [facts,list(reversed(facts))]:
    for q,y in facts:rows.append(dict(facts=order,query=q,target=y,group=f'facts_{count}'))
    a=names[0]
    while True:
     j=r.randrange(length);q=a[:j]+r.choice([c for c in abc if c!=a[j]])+a[j+1:]
     if q not in names and q not in blocked:break
    used.add(q);rows.append(dict(facts=order,query=q,target=2,group=f'near_absent_{count}'))
path=ROOT/'artifacts/multifact_final_frozen.json'
path.write_text(json.dumps(rows),encoding='utf-8')
groups={}
with torch.inference_mode():
 for start in range(0,len(rows),64):
  batch=rows[start:start+64];z,_,_=model(*collate(batch));pred=z.argmax(-1).tolist()
  for p,row in zip(pred,batch):
   g=groups.setdefault(row['group'],dict(correct=0,n=0));g['n']+=1;g['correct']+=p==row['target']
report=dict(checkpoint=engine.checkpoint_sha256,seed=49271835,test_names_disjoint=not bool(used&blocked),groups=groups,training_after_test_creation=False,deployed=False)
(ROOT.parents[1]/'outputs/TSI_WIELE_FAKTOW_NOWY_TEST.json').write_text(json.dumps(report,indent=2),encoding='utf-8')
print(json.dumps(report),flush=True)
