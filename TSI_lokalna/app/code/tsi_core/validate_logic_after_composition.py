from pathlib import Path
import json,random,torch
from logic_engine import TSILogic
from logic import OPERATORS
from network import collate
ROOT=Path(__file__).parent;torch.set_num_threads(1);engine=TSILogic(ROOT/'artifacts/logic_composition_training/step_200.pt')
# Independent reference labels only. They never participate in inference.
def neg(a):return [1,0,2][a]
def ref(op,a,b):
 if op=='NOT':return neg(a)
 if op=='AND':return 1 if 1 in [a,b] else 2 if 2 in [a,b] else 0
 if op=='OR':return 0 if 0 in [a,b] else 2 if 2 in [a,b] else 1
 if op=='IMPLIES':return ref('OR',neg(a),b)
 xor=2 if 2 in [a,b] else int(a==b)
 return xor if op=='XOR' else neg(xor)
r=random.Random(58192734);report=dict(base_sha=engine.base.checkpoint_sha256,groups={},seed=58192734,deployed=False)
with torch.inference_mode():
 for depth in [1,2,3,4]:
  states=torch.tensor([[r.randrange(3) for _ in range(depth+1)] for _ in range(1000)]);prob=torch.nn.functional.one_hot(states[:,0],3).float();gold=states[:,0].tolist()
  for j in range(depth):
   ops=torch.tensor([r.randrange(len(OPERATORS)) for _ in range(1000)]);right=torch.nn.functional.one_hot(states[:,j+1],3).float();prob=engine.logic(prob,right,ops).softmax(-1);gold=[ref(OPERATORS[o],a,b) for o,a,b in zip(ops.tolist(),gold,states[:,j+1].tolist())]
  report['groups'][f'literal_depth_{depth}']=dict(correct=int((prob.argmax(-1)==torch.tensor(gold)).sum()),n=len(gold))
blocked=set(json.loads((ROOT/'artifacts/null_gate_calibration/training_names_seen.json').read_text()))
for file in ROOT.glob('artifacts/*frozen.json'):
 for row in json.loads(file.read_text()):
  if isinstance(row,dict) and 'facts' in row:
   blocked.update(n for n,v in row['facts'])
   if 'query' in row:blocked.add(row['query'])
   blocked.update(row.get('queries',[]))
blocked.update(['lessonLeft','lessonRight','unseenLeft','unseenRight']);seen=set();rows=[];contexts=[];abc='abcdefghijklmnopqrstuvwxyzABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789'
def fresh(length):
 for attempt in range(10000):
  n=''.join(r.choices(abc,k=length))
  if n not in blocked and n not in seen:seen.add(n);return n
 raise RuntimeError('Fresh name sampling exhausted')
for case in range(240):
 count=[2,4,8][case%3];length=[3,4,8,12][case%4];names=[fresh(length) for _ in range(count)];facts=[(n,r.randrange(3)) for n in names];queries=names[:2];values=[v for n,v in facts[:2]]
 if case%2:
  a=names[0]
  for attempt in range(10000):
   j=r.randrange(length);q=a[:j]+r.choice([c for c in abc if c!=a[j]])+a[j+1:]
   if q not in blocked and q not in names:break
  else:raise RuntimeError('Absent name sampling exhausted')
  queries[0]=q;values[0]=2;seen.add(q)
 for q in queries:rows.append(dict(facts=facts,query=q))
 contexts.append(dict(facts=facts,queries=queries,values=values,missing=bool(case%2)))
(ROOT/'artifacts/logic_composition_after_frozen.json').write_text(json.dumps(contexts),encoding='utf-8')
with torch.inference_mode():
 probs=[]
 for start in range(0,len(rows),64):probs.append(engine.base.model(*collate(rows[start:start+64]))[0].softmax(-1))
 probs=torch.cat(probs).reshape(-1,2,3)
 for i,ctx in enumerate(contexts):
  depth=1+i%3;left=probs[i:i+1,0];right=probs[i:i+1,1];a,b=ctx['values'];retrieval_correct=int(left.argmax())==a and int(right.argmax())==b;expr=ctx['queries'][0]
  for j in range(depth):
   op=OPERATORS[(i+j)%len(OPERATORS)];left=engine.apply(op,left,right);a=ref(op,a,b);expr=[op,expr] if op=='NOT' else [op,expr,ctx['queries'][1]]
  group=f'named_depth_{depth}_'+('missing' if ctx['missing'] else 'present');g=report['groups'].setdefault(group,dict(correct=0,n=0,correct_given_correct_retrieval=0,n_correct_retrieval=0));g['n']+=1;correct=int(left.argmax())==a;g['correct']+=correct;g['n_correct_retrieval']+=retrieval_correct;g['correct_given_correct_retrieval']+=correct and retrieval_correct
  if i<6:
   actual=engine.reply(ctx['facts'],expr);assert ['prawda','fałsz','nieznane'].index(actual['answer'])==int(left.argmax())
report['fresh_names_disjoint']=not bool(seen&blocked)
(ROOT.parents[1]/'outputs/TSI_LOGIKA_ZLOZENIA_PO_NAUCE.json').write_text(json.dumps(report,indent=2),encoding='utf-8');print(json.dumps(report),flush=True)
