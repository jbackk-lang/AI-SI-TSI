from pathlib import Path
import torch,random,json,hashlib
from torch import nn
from torch.nn import functional as F
ROOT=Path(__file__).parent;STORE=ROOT/'artifacts/selector_class_balance';STORE.mkdir(exist_ok=True);torch.set_num_threads(1)
source=torch.load(ROOT/'artifacts/language_selector/step_200.pt',weights_only=True,map_location='cpu');cache=torch.load(ROOT/'artifacts/language_selector/training_features.pt',weights_only=True,map_location='cpu');x=cache['features'];gold=cache['targets'];valid=cache['usable'];counts=torch.bincount(gold[valid],minlength=2).float();weights=counts.sum()/counts/2
for path,expected in zip(source['expert_paths'],source['expert_shas']):assert hashlib.sha256(Path(path).read_bytes()).hexdigest()==expected
report=dict(state='running',training_class_counts=counts.tolist(),balanced_class_weights=weights.tolist(),scope='Same fixed training features, optimizer, RNG and learning rate; only class-weighted CE differs; all experts remain frozen',arms={})
for arm in ['uniform_control','balanced_selection']:
 target=STORE/arm;target.mkdir(exist_ok=True)
 if list(target.glob('step_*.pt')):raise RuntimeError('Existing arm; do not duplicate')
 model=nn.Sequential(nn.Linear(278,64),nn.Tanh(),nn.Linear(64,2));model.load_state_dict(source['weights']);optimizer=torch.optim.AdamW(model.parameters(),lr=.001);optimizer.load_state_dict(source['optimizer'])
 for group in optimizer.param_groups:group['lr']=.0005
 torch.set_rng_state(source['torch_rng']);r=random.Random();r.setstate(source['rng']);checks=[]
 for step in range(201,401):
  ids=torch.randint(0,len(x),(128,));keep=valid[ids];out=model(x[ids]);loss=F.cross_entropy(out[keep],gold[ids][keep],weight=weights if arm=='balanced_selection' else None);optimizer.zero_grad();assert torch.isfinite(loss);loss.backward();assert all(torch.isfinite(p.grad).all() for p in model.parameters());optimizer.step();assert all(torch.isfinite(p).all() for p in model.parameters())
  path=target/f'step_{step}.pt';tmp=path.with_suffix('.tmp');torch.save(dict(weights=model.state_dict(),optimizer=optimizer.state_dict(),step=step,model_kind='language_selector',expert_paths=source['expert_paths'],expert_shas=source['expert_shas'],rng=r.getstate(),torch_rng=torch.get_rng_state(),source='language_selector/step_200.pt',training_cache='language_selector/training_features.pt',class_weighting=arm,batch_ids=ids),tmp);tmp.replace(path)
  if step%50==0:
   with torch.no_grad():pred=model(x).argmax(-1)
   checks.append(dict(step=step,loss=float(loss.detach()),class0_correct=int(((pred==0)&(gold==0)&valid).sum()),class1_correct=int(((pred==1)&(gold==1)&valid).sum())));print(arm,checks[-1],flush=True)
 report['arms'][arm]=checks;(ROOT.parents[1]/'outputs/TSI_SELEKTOR_BALANS_KLAS.json').write_text(json.dumps(report,indent=2),encoding='utf-8')
report['state']='completed_requires_independent_validation';(ROOT.parents[1]/'outputs/TSI_SELEKTOR_BALANS_KLAS.json').write_text(json.dumps(report,indent=2),encoding='utf-8')
