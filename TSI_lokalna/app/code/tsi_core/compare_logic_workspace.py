from pathlib import Path
import json,random,torch
from torch.nn import functional as F
from logic import LearnedLogic,OPERATORS
from logic_workspace import LogicWorkspace
ROOT=Path(__file__).parent;STORE=ROOT/'artifacts/logic_workspace_comparison';STORE.mkdir(exist_ok=True)
if list(STORE.glob('*.pt')):raise RuntimeError('Existing trial: inspect before resuming')
torch.set_num_threads(1);torch.manual_seed(192847)
source=torch.load(ROOT/'artifacts/logic_composition_training/step_200.pt',weights_only=True,map_location='cpu');original=LearnedLogic();original.load_state_dict(source['logic_weights']);workspace=LogicWorkspace(original)
def ref(op,a,b):
 if op==0:return [1,0,2][a]
 if op==1:return 1 if 1 in [a,b] else 2 if 2 in [a,b] else 0
 if op==2:return 0 if 0 in [a,b] else 2 if 2 in [a,b] else 1
 if op==4:return ref(2,ref(0,a,b),b)
 xor=2 if 2 in [a,b] else int(a==b)
 return xor if op==3 else [1,0,2][xor]
generator=torch.Generator().manual_seed(5619283)
# Frozen paired schedules: both arms receive the exact same operands/operators.
batches=[(torch.randint(0,3,(64,9),generator=generator),torch.randint(0,6,(64,8),generator=generator)) for _ in range(100)]
tests={depth:(torch.randint(0,3,(1000,depth+1),generator=generator),torch.randint(0,6,(1000,depth),generator=generator)) for depth in [1,2,4,8,16]}
torch.save(dict(batches=batches,tests=tests),STORE/'frozen_schedule.pt')
def run(model,states,operators):
 prob=F.one_hot(states[:,0],3).float();memory=None;truth=states[:,0].tolist();loss=0
 for j in range(operators.shape[1]):
  right=F.one_hot(states[:,j+1],3).float();op=operators[:,j]
  if isinstance(model,LogicWorkspace):z,memory=model(prob,right,op,memory,None)
  else:z=model(prob,right,op)
  truth=[ref(o,a,b) for o,a,b in zip(op.tolist(),truth,states[:,j+1].tolist())]
  loss+=F.cross_entropy(z,torch.tensor(truth));prob=z.softmax(-1)
 return loss/operators.shape[1],prob,torch.tensor(truth)
with torch.no_grad():
 a=torch.eye(3).repeat(18,1);b=torch.eye(3).repeat_interleave(3,0).repeat(6,1);op=torch.arange(6).repeat_interleave(9)
 assert torch.equal(original(a,b,op),workspace(a,b,op)[0])
report=dict(state='running',source='logic_composition_training/step_200.pt',base_sha=source['base_sha'],initial_logits_exactly_preserved=True,memory_width=16,arms={},limitations='Extra memory also adds parameters; this comparison does not isolate memory from capacity')
for name,model in [('probabilities_only',original),('workspace16',workspace)]:
 optimizer=torch.optim.AdamW(model.parameters(),lr=.0005);report['arms'][name]=dict(parameters=sum(p.numel() for p in model.parameters()),checks=[])
 for step,(states,ops) in enumerate(batches,1):
  optimizer.zero_grad();loss,_,_=run(model,states,ops);assert torch.isfinite(loss);loss.backward();assert all(p.grad is None or torch.isfinite(p.grad).all() for p in model.parameters());optimizer.step()
  assert all(torch.isfinite(p).all() for p in model.parameters())
  path=STORE/f'{name}_{step}.pt';tmp=path.with_suffix('.tmp');torch.save(dict(model_kind=name,weights=model.state_dict(),optimizer=optimizer.state_dict(),step=step,torch_rng=torch.get_rng_state(),rng=random.getstate(),base_sha=source['base_sha'],base_path=source['base_path'],memory_width=16,next_batch_index=step,frozen_schedule='frozen_schedule.pt'),tmp);tmp.replace(path)
  if step%25==0:
   result={}
   with torch.no_grad():
    for depth,(s,o) in tests.items():_,p,y=run(model,s,o);result[str(depth)]=dict(correct=int((p.argmax(-1)==y).sum()),n=len(y))
   entry=dict(step=step,depths=result,loss=float(loss.detach()));report['arms'][name]['checks'].append(entry);print(name,entry,flush=True)
   (ROOT.parents[1]/'outputs/TSI_PAMIEC_POSREDNIA_POROWNANIE.json').write_text(json.dumps(report,indent=2),encoding='utf-8')
report['state']='completed_requires_fresh_named_validation';(ROOT.parents[1]/'outputs/TSI_PAMIEC_POSREDNIA_POROWNANIE.json').write_text(json.dumps(report,indent=2),encoding='utf-8')
