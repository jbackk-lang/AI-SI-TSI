from pathlib import Path
import json,random,torch
from torch.nn import functional as F
from tsi import TSI
from network import collate
from logic import LearnedLogic
from logic_workspace import LogicWorkspace
ROOT=Path(__file__).parent;torch.set_num_threads(1);r=random.Random(5729184);generator=torch.Generator().manual_seed(6819274)
def ref(op,a,b):
 if op==0:return [1,0,2][a]
 if op==1:return 1 if 1 in [a,b] else 2 if 2 in [a,b] else 0
 if op==2:return 0 if 0 in [a,b] else 2 if 2 in [a,b] else 1
 if op==4:return ref(2,ref(0,a,b),b)
 xor=2 if 2 in [a,b] else int(a==b)
 return xor if op==3 else [1,0,2][xor]
models={}
for kind in ['probabilities_only','workspace16']:
 cp=torch.load(ROOT/f'artifacts/logic_workspace_comparison/{kind}_100.pt',weights_only=True,map_location='cpu');model=LearnedLogic() if kind=='probabilities_only' else LogicWorkspace(LearnedLogic());model.load_state_dict(cp['weights']);model.eval();models[kind]=model
base=TSI(ROOT/'artifacts/best/null_gate_75.pt');assert base.checkpoint_sha256==cp['base_sha']
def tree(model,probs,states,ops):
 memory=None;truth=states.tolist();level=0
 while probs.shape[1]>1:
  batch,n,_=probs.shape;count=n//2;operator=ops[level];left=probs[:,::2].reshape(-1,3);right=probs[:,1::2].reshape(-1,3)
  if isinstance(model,LogicWorkspace):
   lm=memory[:,::2].reshape(-1,16) if memory is not None else None;rm=memory[:,1::2].reshape(-1,16) if memory is not None else None;z,m=model(left,right,operator.reshape(-1),lm,rm);memory=m.reshape(batch,count,16)
  else:z=model(left,right,operator.reshape(-1))
  probs=z.softmax(-1).reshape(batch,count,3);truth=[[ref(o,a,b) for o,a,b in zip(operator[i].tolist(),row[::2],row[1::2])] for i,row in enumerate(truth)];level+=1
 return probs[:,0].argmax(-1),torch.tensor([v[0] for v in truth])
report=dict(seed=5729184,arms={k:{} for k in models},base_sha=base.checkpoint_sha256,new_named_fullnames_disjoint=True,deployed=False)
with torch.inference_mode():
 for depth in [1,2,3,4,5]:
  for alphabet in [2,3]:
   states=torch.randint(0,alphabet,(1000,2**depth),generator=generator);probs=F.one_hot(states,3).float();ops=[torch.randint(0,6,(1000,2**(depth-level-1)),generator=generator) for level in range(depth)]
   for kind,model in models.items():pred,gold=tree(model,probs,states,ops);report['arms'][kind][f'tree_depth_{depth}_states_{alphabet}']=dict(correct=int((pred==gold).sum()),n=len(gold))
blocked=set(json.loads((ROOT/'artifacts/null_gate_calibration/training_names_seen.json').read_text()))
for file in ROOT.glob('artifacts/*frozen.json'):
 data=json.loads(file.read_text())
 if not isinstance(data,list):continue
 for row in data:
  if isinstance(row,dict) and 'facts' in row:
   blocked.update(n for n,v in row['facts']);blocked.update(row.get('queries',[]))
   if 'query' in row:blocked.add(row['query'])
abc='abcdefghijklmnopqrstuvwxyzABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789';seen=set();contexts=[];rows=[]
def fresh(length):
 for attempt in range(10000):
  n=''.join(r.choices(abc,k=length))
  if n not in blocked and n not in seen:seen.add(n);return n
 raise RuntimeError('Name sampling exhausted')
for case in range(240):
 length=[3,4,8,12][case%4];names=[fresh(length) for _ in range(8)];facts=[(n,r.randrange(3)) for n in names];queries=names[:4];states=[v for n,v in facts[:4]]
 if case%2:queries[0]=fresh(length);states[0]=2
 contexts.append(dict(facts=facts,queries=queries,states=states))
 for q in queries:rows.append(dict(facts=facts,query=q))
(ROOT/'artifacts/workspace_tree_frozen.json').write_text(json.dumps(contexts),encoding='utf-8')
with torch.inference_mode():
 probabilities=[]
 for i in range(0,len(rows),64):probabilities.append(base.model(*collate(rows[i:i+64]))[0].softmax(-1))
 probabilities=torch.cat(probabilities).reshape(240,4,3);states=torch.tensor([row['states'] for row in contexts]);ops=[torch.randint(0,6,(240,2),generator=generator),torch.randint(0,6,(240,1),generator=generator)]
 for kind,model in models.items():
  pred,gold=tree(model,probabilities,states,ops);retrieval=(probabilities.argmax(-1)==states).all(-1)
  report['arms'][kind]['named_branching']=dict(correct=int((pred==gold).sum()),n=240,correct_given_correct_retrieval=int(((pred==gold)&retrieval).sum()),n_correct_retrieval=int(retrieval.sum()))
report['new_named_fullnames_disjoint']=not bool(seen&blocked)
(ROOT.parents[1]/'outputs/TSI_PAMIEC_DRZEWA_SWIEZY_TEST.json').write_text(json.dumps(report,indent=2),encoding='utf-8');print(json.dumps(report),flush=True)
