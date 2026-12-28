from pathlib import Path
import json,random,hashlib,torch
from torch.nn import functional as F
from builder import NetworkConstructor
from tsi import TSI
from network import collate
from growth import expand
import copy
ROOT=Path(__file__).parent;OUT=ROOT.parents[1]/'outputs';STORE=ROOT/'artifacts/retention_control';STORE.mkdir(exist_ok=True)
torch.set_num_threads(1);torch.manual_seed(825193)
source=TSI().model;oldcp=torch.load(ROOT/'artifacts/candidate_150.pt',weights_only=True,map_location='cpu')
previous=json.loads((ROOT/'artifacts/independent_frozen.json').read_text());first=json.loads((ROOT/'artifacts/holdout_frozen.json').read_text());tests=first+previous
blocked={name for row in tests for name,value in row['facts']}|{row['query'] for row in tests}
contract=dict(oldcp['contract']);contract.update(parameter_budget=125000,training_revision='missing-near curriculum with positive replay; matched 150 updates per arm',growth_policy='preserve outputs before learning; compare both capacities with same batches')
constructor=NetworkConstructor(contract);candidate,trace=constructor.build();width=trace['states']['candidate']['width'];grown=expand(source,width)
(STORE/'growth_plan_frozen.json').write_text(json.dumps(dict(contract=contract,trace=trace),ensure_ascii=False,indent=2),encoding='utf-8')
def predictions(model,rows):
 result=[];model.eval()
 with torch.no_grad():
  for start in range(0,len(rows),64):z,_,_=model(*collate(rows[start:start+64]));result+=z.argmax(-1).tolist()
 return result
basepred=predictions(source,tests);grownpred=predictions(grown,tests);assert basepred==grownpred
teacher=copy.deepcopy(grown).eval()
for parameter in teacher.parameters():parameter.requires_grad_(False)
r=random.Random(719384);abc='abcdefghijklmnopqrstuvwxyzABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789';batches=[];seen=set(json.loads((ROOT/'artifacts/training_names_seen.json').read_text()))
def word():
 while True:
  a=''.join(r.choices(abc,k=r.randrange(2,13)))
  if a not in blocked:seen.add(a);return a
def changed(a):
 while True:
  j=r.randrange(len(a));b=a[:j]+r.choice([c for c in abc if c!=a[j]])+a[j+1:]
  if b not in blocked:seen.add(b);return b
for step in range(150):
 rows=[]
 for j in range(8):
  a=word();b=changed(a) if j%2==0 else word()
  while a==b:b=word()
  absent=changed(a)
  while absent in [a,b]:absent=changed(a)
  s=j%3;t=(j//3)%3
  for facts in [[(a,s),(b,t)],[(b,t),(a,s)]]:
   for q,y,ptr in [(a,s,0),(b,t,1),(absent,2,-1)]:
    address=next(k for k,f in enumerate(facts) if f[0]==q) if ptr>=0 else -1
    rows.append(dict(facts=facts,query=q,target=y,address=address))
 batches.append(rows)
report=dict(method='Matched batches; KL weight 1 only on online examples teacher answers correctly; no test rows trained',sources=['https://arxiv.org/abs/1606.09282'],state='running',growth_initial_predictions_preserved=True,base_parameters=sum(p.numel() for p in source.parameters()),grown_parameters=sum(p.numel() for p in grown.parameters()),arms={})
for name,model in [('uniform_control',copy.deepcopy(grown)),('correct_teacher_guard',copy.deepcopy(grown))]:
 optimizer=torch.optim.AdamW(model.parameters(),lr=.001);report['current_arm']=name;report['arms'][name]=[]
 saved=sorted(STORE.glob(name+'_*.pt'),key=lambda p:int(p.stem.rsplit('_',1)[1]))
 resume_step=0
 if saved:
  cp=torch.load(saved[-1],weights_only=True,map_location='cpu');model.load_state_dict(cp['weights']);optimizer.load_state_dict(cp['optimizer']);torch.set_rng_state(cp['torch_rng']);resume_step=int(saved[-1].stem.rsplit('_',1)[1])
 for step,rows in enumerate(batches,1):
  if step<=resume_step:continue
  model.train();inputs=collate(rows);gold=torch.tensor([row['target'] for row in rows]);address=torch.tensor([row['address'] if row['address']>=0 else inputs[1].shape[1] for row in rows]);optimizer.zero_grad();z,scores,attn=model(*inputs);loss=F.cross_entropy(z,gold)+.2*F.cross_entropy(scores,address);
  if name=='correct_teacher_guard':
   with torch.no_grad():tz,_,_=teacher(*inputs);correct=tz.argmax(-1)==gold
   if correct.any():loss=loss+F.kl_div(F.log_softmax(z[correct],-1),F.softmax(tz[correct],-1),reduction='batchmean')
  loss.backward();torch.nn.utils.clip_grad_norm_(model.parameters(),1);optimizer.step()
  spec=dict(model_kind='addressed_memory_v1',width=model.width,max_name=model.max_name,max_facts=model.max_facts,parameters=sum(p.numel() for p in model.parameters()))
  destination=STORE/f'{name}_{step}.pt';temporary=destination.with_suffix('.tmp')
  torch.save(dict(weights=model.state_dict(),optimizer=optimizer.state_dict(),spec=spec,contract=contract,rng=r.getstate(),torch_rng=torch.get_rng_state(),step=150+step,arm=name,next_batch_index=step,batches=batches,teacher_source='candidate_150.pt',checkpoint_policy='every update; atomic rename'),temporary);temporary.replace(destination)
  if step%50==0:
   pred=predictions(model,tests);goldtest=[row['target'] for row in tests];entry=dict(step=step,correct=sum(p==y for p,y in zip(pred,goldtest)),n=len(tests),lost_baseline_correct=sum(b==y and p!=y for b,p,y in zip(basepred,pred,goldtest)),loss=float(loss.detach()));report['arms'][name].append(entry)
   spec=dict(model_kind='addressed_memory_v1',width=model.width,max_name=model.max_name,max_facts=model.max_facts,parameters=sum(p.numel() for p in model.parameters()))
   (OUT/'TSI_OCHRONA_ODPOWIEDZI.json').write_text(json.dumps(report,indent=2),encoding='utf-8');print(name,entry,flush=True)
report['state']='completed_requires_new_independent_test';(OUT/'TSI_OCHRONA_ODPOWIEDZI.json').write_text(json.dumps(report,indent=2),encoding='utf-8');(STORE/'training_names_seen.json').write_text(json.dumps(sorted(seen)),encoding='utf-8')
