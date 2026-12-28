from pathlib import Path
import json,random,hashlib,torch
from tsi import TSI
from network import collate
ROOT=Path(__file__).parent;OUT=ROOT.parents[1]/'outputs';torch.set_num_threads(1);engine=TSI();model=engine.model
seen=set(json.loads((ROOT/'artifacts/training_names_seen.json').read_text()));old=json.loads((ROOT/'artifacts/holdout_frozen.json').read_text());blocked=seen|{name for row in old for name,value in row['facts']};rng=random.Random(58917342);alphabet='abcdefghijklmnopqrstuvwxyzABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789';rows=[];names=set()
def fresh(length):
 while True:
  name=''.join(rng.choices(alphabet,k=length))
  if name not in blocked:names.add(name);return name
def add_pair(a,b,group):
 for s in range(3):
  for t in range(3):
   for facts in [[(a,s),(b,t)],[(b,t),(a,s)]]:
    for q,y in [(a,s),(b,t)]:rows.append(dict(facts=facts,query=q,target=y,group=group))
for group in ['random','first_difference','middle_difference','last_difference','prefix_length']:
 for k in range(8):
  length=[2,4,8,12][k%4];a=fresh(length)
  while True:
   if group=='random':b=fresh(length)
   elif group=='prefix_length':b=a+rng.choice(alphabet)
   else:
    j=0 if group=='first_difference' else length//2 if group=='middle_difference' else length-1;c=rng.choice([c for c in alphabet if c!=a[j]]);b=a[:j]+c+a[j+1:]
   if b!=a and b not in blocked:break
  names.add(b);add_pair(a,b,group)
  absent=fresh(length)
  while absent in [a,b]:absent=fresh(length)
  rows.append(dict(facts=[(a,0),(b,1)],query=absent,target=2,group='missing_far'))
  near=a[:-1]+rng.choice([c for c in alphabet if c!=a[-1]])
  if near not in [a,b] and near not in blocked:names.add(near);rows.append(dict(facts=[(a,0),(b,1)],query=near,target=2,group='missing_near'))
for k in range(8):q=fresh(8);rows.append(dict(facts=[],query=q,target=2,group='empty_memory'))
encoded=json.dumps(rows,sort_keys=True);(ROOT/'artifacts/independent_frozen.json').write_text(encoded,encoding='utf-8');pred=[]
with torch.inference_mode():
 for start in range(0,len(rows),64):z,_,_=model(*collate(rows[start:start+64]));pred+=z.argmax(-1).tolist()
groups={}
for p,row in zip(pred,rows):g=groups.setdefault(row['group'],dict(correct=0,n=0));g['n']+=1;g['correct']+=int(p==row['target'])
checks={};probe=[dict(facts=[('scope7',0),('scope8',1)],query='scope8'),dict(facts=[('scope8',1),('scope7',0)],query='scope8')]
with torch.inference_mode():z,_,_=model(*collate(probe))
checks['fact_order_invariance']=bool(torch.allclose(z[0],z[1],atol=1e-6));checks['test_names_disjoint_training_and_first_holdout']=not bool(names&blocked)
try:engine.reply([('a',0),('b',1),('c',2)],'a');checks['reject_excess_facts']=False
except ValueError:checks['reject_excess_facts']=True
report=dict(name='timderSI',short_name='TSI',checkpoint_sha256=engine.checkpoint_sha256,independent_test_sha256=hashlib.sha256(encoded.encode()).hexdigest(),seed=58917342,training_after_test_creation=False,correct=sum(p==r['target'] for p,r in zip(pred,rows)),n=len(rows),groups=groups,checks=checks,activated=False)
(OUT/'TSI_NIEZALEZNA_WERYFIKACJA.json').write_text(json.dumps(report,ensure_ascii=False,indent=2),encoding='utf-8');(ROOT/'artifacts/independent_report.json').write_text(json.dumps(report,ensure_ascii=False,indent=2),encoding='utf-8');print(json.dumps(report,ensure_ascii=False),flush=True);assert all(checks.values())
