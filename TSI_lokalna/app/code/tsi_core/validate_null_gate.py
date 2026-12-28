from pathlib import Path
import json,random,torch
from tsi import TSI
from network import collate
ROOT=Path(__file__).parent
torch.set_num_threads(1)
engine=TSI(ROOT/'artifacts/null_gate_calibration/step_75.pt')
model=engine.model
# Capacity extension is an isolated inference probe, not a deployed contract.
model.max_facts=8
blocked=set(json.loads((ROOT/'artifacts/null_gate_calibration/training_names_seen.json').read_text()))
for filename in ['holdout_frozen.json','independent_frozen.json','readiness_frozen.json','multifact_final_frozen.json','consolidation_fresh_frozen.json']:
 for row in json.loads((ROOT/'artifacts'/filename).read_text()):
  blocked.add(row['query']);blocked.update(n for n,v in row['facts'])
r=random.Random(71392846);rows=[];used=set()
abc='abcdefghijklmnopqrstuvwxyzABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789'
def fresh(length):
 for attempt in range(10000):
  n=''.join(r.choices(abc,k=length))
  if n not in blocked and n not in used:used.add(n);return n
 raise RuntimeError("Fresh-name sampling exhausted")
for count in [2,3,4,6,8]:
 for length in [3,4,8,12]:
  for case in range(12):
   names=[fresh(length) for _ in range(count)]
   if case%2==0:
    a=names[0]
    for attempt in range(10000):
     j=r.randrange(length);b=a[:j]+r.choice([c for c in abc if c!=a[j]])+a[j+1:]
     if b not in blocked and b not in used:break
    else:raise RuntimeError("Fresh near-pair sampling exhausted")
    names[1]=b;used.add(b)
   facts=[(n,r.randrange(3)) for n in names]
   for order in [facts,list(reversed(facts))]:
    for q,y in facts:rows.append(dict(facts=order,query=q,target=y,group=f'facts_{count}'))
    a=names[0]
    for attempt in range(10000):
     j=r.randrange(length);q=a[:j]+r.choice([c for c in abc if c!=a[j]])+a[j+1:]
     if q not in names and q not in blocked:break
    else:raise RuntimeError("Fresh absent sampling exhausted")
    used.add(q);rows.append(dict(facts=order,query=q,target=2,group=f'near_absent_{count}'))
path=ROOT/'artifacts/null_gate_fresh_frozen.json'
path.write_text(json.dumps(rows),encoding='utf-8')
groups={};candidate_predictions=[]
with torch.inference_mode():
 for start in range(0,len(rows),64):
  batch=rows[start:start+64];z,_,_=model(*collate(batch));pred=z.argmax(-1).tolist();candidate_predictions+=pred
  for p,row in zip(pred,batch):
   g=groups.setdefault(row['group'],dict(correct=0,n=0));g['n']+=1;g['correct']+=p==row['target']
baseline_engine=TSI(ROOT/'artifacts/best/near_absence_175.pt');baseline_engine.model.max_facts=8;baseline_predictions=[]
with torch.inference_mode():
 for start in range(0,len(rows),64):baseline_predictions+=baseline_engine.model(*collate(rows[start:start+64]))[0].argmax(-1).tolist()
baseline_groups={}
for pred,row in zip(baseline_predictions,rows):
 g=baseline_groups.setdefault(row['group'],dict(correct=0,n=0));g['n']+=1;g['correct']+=pred==row['target']
report=dict(baseline_groups=baseline_groups,lost=sum(b==row['target'] and c!=row['target'] for b,c,row in zip(baseline_predictions,candidate_predictions,rows)),gained=sum(b!=row['target'] and c==row['target'] for b,c,row in zip(baseline_predictions,candidate_predictions,rows)),checkpoint=engine.checkpoint_sha256,seed=71392846,test_names_disjoint=not bool(used&blocked),groups=groups,training_after_test_creation=False,deployed=False)
(ROOT.parents[1]/'outputs/TSI_KALIBRACJA_SWIEZY_TEST.json').write_text(json.dumps(report,indent=2),encoding='utf-8')
print(json.dumps(report),flush=True)
