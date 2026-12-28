from pathlib import Path
import json,random,hashlib,torch
from torch.nn import functional as F
from tsi import TSI
from network import collate
from logic import LearnedLogic,OPERATORS
ROOT=Path(__file__).parent;STORE=ROOT/'artifacts/logic_composition_training';STORE.mkdir(exist_ok=True)
if list(STORE.glob('step_*.pt')):raise RuntimeError('Inspect existing run before resume')
torch.set_num_threads(1);torch.manual_seed(824193);r=random.Random(492817)
engine=TSI(ROOT/'artifacts/best/null_gate_75.pt');base=engine.model
for p in base.parameters():p.requires_grad_(False)
snapshot={k:v.clone() for k,v in base.state_dict().items()}
logic=LearnedLogic();previous=torch.load(ROOT/'artifacts/logic_foundation/step_75.pt',weights_only=True,map_location='cpu');logic.load_state_dict(previous['logic_weights']);optimizer=torch.optim.AdamW(logic.parameters(),lr=.001);optimizer.load_state_dict(previous['optimizer'])
for group in optimizer.param_groups:group['lr']=.001
# Truth functions are exclusively supervised-data labels, never inference.
def neg(a):return [1,0,2][a]
def conjunction(a,b):return 1 if 1 in [a,b] else 2 if 2 in [a,b] else 0
def disjunction(a,b):return 0 if 0 in [a,b] else 2 if 2 in [a,b] else 1
def gold(op,a,b):
 if op=='NOT':return neg(a)
 if op=='AND':return conjunction(a,b)
 if op=='OR':return disjunction(a,b)
 if op=='IMPLIES':return disjunction(neg(a),b)
 xor=2 if 2 in [a,b] else int(a==b)
 return xor if op=='XOR' else neg(xor)
def dataset(prefix):
 rows=[];targets=[];ops=[]
 for op in OPERATORS:
  for a in range(3):
   for b in range(3):
    names=[prefix+'Left',prefix+'Right'];facts=list(zip(names,[a,b]))
    rows.extend([dict(facts=facts,query=names[0]),dict(facts=facts,query=names[1])]);targets.append(gold(op,a,b));ops.append(OPERATORS.index(op))
 with torch.no_grad():prob=base(*collate(rows))[0].softmax(-1)
 return prob[::2],prob[1::2],torch.tensor(ops),torch.tensor(targets)
train=dataset('lesson');test=dataset('unseen');literal=(F.one_hot(torch.tensor([a for op in OPERATORS for a in range(3) for b in range(3)]),3).float(),F.one_hot(torch.tensor([b for op in OPERATORS for a in range(3) for b in range(3)]),3).float(),train[2],train[3])
report=dict(state='running',base_sha=engine.checkpoint_sha256,base_frozen=True,logic_parameters=sum(p.numel() for p in logic.parameters()),checks=[],scope='Structured operator and operands; no natural-language parser or recursive expressions yet')
for step in range(1,201):
 optimizer.zero_grad();loss=F.cross_entropy(logic(*train[:3]),train[3])+F.cross_entropy(logic(*literal[:3]),literal[3])
 states=torch.randint(0,3,(64,4));prob=F.one_hot(states[:,0],3).float();truth=states[:,0].tolist()
 for depth in range(3):
  op=torch.randint(0,len(OPERATORS),(64,));right=F.one_hot(states[:,depth+1],3).float();z=logic(prob,right,op);truth=[gold(OPERATORS[o],a,b) for o,a,b in zip(op.tolist(),truth,states[:,depth+1].tolist())];loss+=F.cross_entropy(z,torch.tensor(truth));prob=z.softmax(-1)
 assert torch.isfinite(loss)
 loss.backward();assert all(p.grad is None or torch.isfinite(p.grad).all() for p in logic.parameters());optimizer.step()
 assert all(torch.isfinite(p).all() for p in logic.parameters())
 path=STORE/f'step_{step}.pt';tmp=path.with_suffix('.tmp');torch.save(dict(logic_weights=logic.state_dict(),optimizer=optimizer.state_dict(),step=step,base_sha=engine.checkpoint_sha256,base_path=str(ROOT/'artifacts/best/null_gate_75.pt'),torch_rng=torch.get_rng_state(),rng=r.getstate(),operators=OPERATORS),tmp);tmp.replace(path)
 if step%25==0:
  with torch.no_grad():pred=logic(*test[:3]).argmax(-1);lp=logic(*literal[:3]).argmax(-1)
  entry=dict(step=step,named_correct=int((pred==test[3]).sum()),literal_correct=int((lp==literal[3]).sum()),n=54,loss=float(loss.detach()),base_bitwise_unchanged=all(torch.equal(v,snapshot[k]) for k,v in base.state_dict().items()));report['checks'].append(entry);print(entry,flush=True)
  (ROOT.parents[1]/'outputs/TSI_NAUKA_ZLOZEN_LOGIKI.json').write_text(json.dumps(report,indent=2),encoding='utf-8')
  # Complete bounded compositional training; primitive accuracy alone is insufficient.
report['state']='completed_requires_new_independent_composition_test';(ROOT.parents[1]/'outputs/TSI_NAUKA_ZLOZEN_LOGIKI.json').write_text(json.dumps(report,indent=2),encoding='utf-8')
