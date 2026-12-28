from pathlib import Path
import json,random,hashlib,torch
from torch.nn import functional as F
from builder import NetworkConstructor,ProtocolError,fingerprint
from network import collate,AddressedMemoryNetwork
ROOT=Path(__file__).parent;OUT=ROOT.parents[1]/'outputs';ART=ROOT/'artifacts';ART.mkdir(exist_ok=True)
torch.set_num_threads(1);torch.manual_seed(912731)
held_pairs=[('baza7','baza8'),('signalA','signalB'),('ab','ba'),('A','Z'),('name1','name10'),('x7','x8'),('rzeka2','rzeka3'),('AAA1','AAA2'),('krotka','dluzsza'),('prefix','prefixx'),('metryka4','metryka5'),('leaf','root')]
forbidden={n for p in held_pairs for n in p};hold=[]
for a,b in held_pairs:
 for s in range(3):
  for t in range(3):
   for facts in [[(a,s),(b,t)],[(b,t),(a,s)]]:
    for q,y in [(a,s),(b,t)]:hold.append(dict(facts=facts,query=q,target=y))
 hold.append(dict(facts=[(a,0),(b,1)],query='missingQ',target=2))
hold.append(dict(facts=[],query='missingQ',target=2))
encoded=json.dumps(hold,ensure_ascii=False,sort_keys=True);(ART/'holdout_frozen.json').write_text(encoded,encoding='utf-8');hold_hash=hashlib.sha256(encoded.encode()).hexdigest()
contract=dict(task='variable_binding',state_count=3,max_facts=2,max_name=16,parameter_budget=50000,holdout_policy='full test names excluded from generator; train seed 472931; holdout SHA256 '+hold_hash)
(ART/'contract_frozen.json').write_text(json.dumps(contract,ensure_ascii=False,indent=2),encoding='utf-8')
constructor=NetworkConstructor(contract);model,trace=constructor.build();trace['construction_sha256']=fingerprint(trace['states']['candidate']);(ART/'construction_trace.json').write_text(json.dumps(trace,ensure_ascii=False,indent=2),encoding='utf-8')
torch.save(dict(weights=model.state_dict(),spec=trace['states']['candidate'],contract=contract,torch_rng=torch.get_rng_state()),ART/'initial.pt')
checks={}
try:bad=dict(contract);bad['state_count']=2;constructor.workflow.run(bad);checks['reject_changed_contract']=False
except ProtocolError:checks['reject_changed_contract']=True
try:bad=dict(contract);bad['parameter_budget']=1;NetworkConstructor(bad).build();checks['reject_impossible_budget']=False
except ProtocolError:checks['reject_impossible_budget']=True
probe=[dict(facts=[('abc',0),('abd',1)],query='abc')];inp=collate(probe);model.eval()
with torch.no_grad():z,_,p=model(*inp);empty_z,_,empty_p=model(*collate([dict(facts=[],query='abc')]))
checks['empty_memory_finite']=bool(torch.isfinite(empty_z).all()) and bool(torch.isfinite(empty_p).all())
checks['initial_weights_finite']=all(bool(torch.isfinite(p).all()) for p in model.parameters())
checks['actual_timdr_stages']=[x['stage'] for x in trace['trace']]==['claims','sources','candidate','validation']
checks['no_empirical_verdict_generated']=trace['empirical_verdict']=='INCONCLUSIVE'
# Validation labels are never supplied to model.forward.
def evaluate(rows):
 predictions=[];pointer=[]
 model.eval()
 with torch.no_grad():
  for start in range(0,len(rows),64):
   part=rows[start:start+64];logits,scores,attention=model(*collate(part));predictions+=logits.argmax(-1).tolist();pointer+=scores.argmax(-1).tolist()
 targets=[r['target'] for r in rows];return dict(correct=sum(a==b for a,b in zip(predictions,targets)),n=len(rows),predictions=predictions)
baseline=evaluate(hold);rng=random.Random(472931);alphabet='abcdefghijklmnopqrstuvwxyzABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789';seen=set()
def word():
 while True:
  v=''.join(rng.choices(alphabet,k=rng.randrange(1,13)))
  if v not in forbidden and v!='missingQ':seen.add(v);return v
optimizer=torch.optim.AdamW(model.parameters(),lr=.002)
steps=[]
for step in range(1,151):
 rows=[]
 for j in range(32):
  a=word();b=word()
  if j%2==0:
   pos=rng.randrange(len(a));c=rng.choice([c for c in alphabet if c!=a[pos]]);b=a[:pos]+c+a[pos+1:]
   if b in forbidden:b=word()
   else:seen.add(b)
  while a==b:b=word()
  s=j%3;t=(j//3)%3;facts=[(a,s),(b,t)]
  if rng.random()<.5:facts.reverse()
  if j%8==7:q=word();target=2;address=-1
  elif j%2==0:q=a;target=s;address=next(k for k,f in enumerate(facts) if f[0]==a)
  else:q=b;target=t;address=next(k for k,f in enumerate(facts) if f[0]==b)
  rows.append(dict(facts=facts,query=q,target=target,address=address))
 inputs=collate(rows);gold=torch.tensor([r['target'] for r in rows]);address=torch.tensor([r['address'] if r['address']>=0 else inputs[1].shape[1] for r in rows])
 model.train();optimizer.zero_grad();z,scores,attn=model(*inputs);loss=F.cross_entropy(z,gold)+.2*F.cross_entropy(scores,address);loss.backward();torch.nn.utils.clip_grad_norm_(model.parameters(),1);optimizer.step()
 if step%50==0:steps.append(dict(step=step,training_loss=float(loss.detach())));print('learning check',step,float(loss.detach()),flush=True)
checks['heldout_names_never_generated']=not bool(seen&forbidden)
final=evaluate(hold);torch.save(dict(weights=model.state_dict(),optimizer=optimizer.state_dict(),spec=trace['states']['candidate'],contract=contract,rng=rng.getstate(),torch_rng=torch.get_rng_state(),step=150),ART/'candidate_150.pt')
checks['trained_weights_finite']=all(bool(torch.isfinite(p).all()) for p in model.parameters())
report=dict(status='constructor_and_network_built',coordinator='actual vendored TIMDRWorkflow',contract=contract,architecture=trace['states']['candidate'],checks=checks,baseline={k:v for k,v in baseline.items() if k!='predictions'},trained={k:v for k,v in final.items() if k!='predictions'},learning_steps=steps,activated=False,empirical_verdict='INCONCLUSIVE',scope='structured two-fact binding; development experiment, not general language or TIMDR advantage proof')
(OUT/'TIMDR_KONSTRUKTOR_SIECI_WYNIK.json').write_text(json.dumps(report,ensure_ascii=False,indent=2),encoding='utf-8');(ART/'report.json').write_text(json.dumps(report,ensure_ascii=False,indent=2),encoding='utf-8');print(json.dumps(report,ensure_ascii=False),flush=True)
assert all(checks.values())
