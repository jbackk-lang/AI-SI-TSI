from pathlib import Path
import torch,random,json,hashlib
from torch import nn
from torch.nn import functional as F
from language_selector import LanguageSelector
ROOT=Path(__file__).parent;STORE=ROOT/'artifacts/selector_quality_comparison';STORE.mkdir(exist_ok=True);torch.set_num_threads(1)
source_path=ROOT/'artifacts/selector_class_balance/balanced_selection/step_400.pt';source=torch.load(source_path,weights_only=True,map_location='cpu');experts=LanguageSelector.from_checkpoint(source_path);rows=torch.load(ROOT/'artifacts/language_selector/training_rows.pt',weights_only=True)['rows'];cache=torch.load(ROOT/'artifacts/language_selector/training_features.pt',weights_only=True);x=cache['features'];gold=cache['targets'];valid=cache['usable'];correct=[]
for begin in range(0,len(rows),64):
 batch=rows[begin:begin+64];_,outputs=experts.features([row['text'] for row in batch]);columns=[]
 for o,p,t in outputs:
  ops=o.argmax(-1);args=p.argmax(-1);flags=[]
  for i,row in enumerate(batch):
   count=1 if row['operator'] in [0,6] else 2;expected=[row['text'][row['spans'][j]:row['spans'][j+1]+1] for j in [0,2]][:count];actual=[t[i][int(k)][0] for k in args[i,:count]];flags.append(int(ops[i])==row['operator'] and actual==expected)
  columns.append(torch.tensor(flags))
 correct.append(torch.stack(columns,-1));print('quality cached',min(begin+64,len(rows)),flush=True) if begin%1024==0 else None
quality=torch.cat(correct).float();assert torch.equal(quality.bool().any(-1),valid);torch.save(dict(quality=quality,scope='Expert correctness from TRAINING op and argument labels only'),STORE/'quality_training_labels.pt');counts=torch.bincount(gold[valid],minlength=2).float();weights=counts.sum()/counts/2;report=dict(state='running',both_correct_training=int((quality.bool().all(-1)).sum()),eligible=int(valid.sum()),arms={},scope='Same eligible rows/features/optimizer/RNG; compare preference CE with independent parser-correctness BCE; no test gold, no expert changes')
for arm in ['preference_control','quality_scores']:
 target=STORE/arm;target.mkdir(exist_ok=True)
 if list(target.glob('step_*.pt')):raise RuntimeError('Existing arm; do not duplicate')
 model=nn.Sequential(nn.Linear(278,64),nn.Tanh(),nn.Linear(64,2));model.load_state_dict(source['weights']);optimizer=torch.optim.AdamW(model.parameters(),lr=.0005);optimizer.load_state_dict(source['optimizer']);torch.set_rng_state(source['torch_rng']);r=random.Random();r.setstate(source['rng']);checks=[]
 for step in range(401,501):
  ids=torch.randint(0,len(x),(128,));mask=valid[ids];out=model(x[ids]);loss=F.cross_entropy(out[mask],gold[ids][mask],weight=weights) if arm=='preference_control' else F.binary_cross_entropy_with_logits(out[mask],quality[ids][mask]);optimizer.zero_grad();assert torch.isfinite(loss);loss.backward();assert all(torch.isfinite(p.grad).all() for p in model.parameters());optimizer.step();assert all(torch.isfinite(p).all() for p in model.parameters())
  path=target/f'step_{step}.pt';tmp=path.with_suffix('.tmp');torch.save(dict(weights=model.state_dict(),optimizer=optimizer.state_dict(),step=step,model_kind='language_selector',expert_paths=source['expert_paths'],expert_shas=source['expert_shas'],rng=r.getstate(),torch_rng=torch.get_rng_state(),source=str(source_path),selector_objective=arm,batch_ids=ids),tmp);tmp.replace(path)
  if step%50==0:
   with torch.no_grad():pred=model(x).argmax(-1);selected=quality[torch.arange(len(x)),pred].bool()
   checks.append(dict(step=step,loss=float(loss.detach()),training_selected_correct=int(selected[valid].sum()),eligible=int(valid.sum())));print(arm,checks[-1],flush=True)
 report['arms'][arm]=checks;(ROOT.parents[1]/'outputs/TSI_SELEKTOR_OCENA_POPRAWNOSCI.json').write_text(json.dumps(report,indent=2),encoding='utf-8')
report['state']='completed_requires_new_independent_validation';(ROOT.parents[1]/'outputs/TSI_SELEKTOR_OCENA_POPRAWNOSCI.json').write_text(json.dumps(report,indent=2),encoding='utf-8')
