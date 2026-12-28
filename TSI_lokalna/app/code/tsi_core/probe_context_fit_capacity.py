from pathlib import Path
import json,torch,random
from torch.nn import functional as F
from system import TSISystem
from language import LANGUAGE_OPERATORS
ROOT=Path(__file__).parent;torch.set_num_threads(1)
source=ROOT/'artifacts/word_frame_curriculum/balanced_frames/step_1900.pt'
rows=torch.load(ROOT/'artifacts/word_frame_curriculum/balanced_frames/step_1802.pt',weights_only=True,map_location='cpu')['last_batch']
store=ROOT/'artifacts/context_fit_capacity';store.mkdir(exist_ok=True)
if list(store.glob('*/step_*.pt')):raise RuntimeError('Existing diagnostic; inspect before duplicate')
report={'scope':'Fixed training batch fit diagnostic, fresh optimizers BOTH, not generalization or deployable training','arms':{}}
for arm in ['frozen_context','trainable_context']:
 torch.manual_seed(638192);r=random.Random(638192);system=TSISystem(source);model=system.language
 for p in model.parameters():p.requires_grad_(False)
 for module in [model.operator,model.arguments,model.attention_score,model.attention_delta]+([model.context] if arm=='trainable_context' else []):
  for p in module.parameters():p.requires_grad_(True)
 optimizer=torch.optim.AdamW([p for p in model.parameters() if p.requires_grad],lr=.0003)
 snapshot={k:v.clone() for k,v in model.memory.state_dict().items()};checks=[];target=store/arm;target.mkdir(exist_ok=True)
 for step in range(51):
  model.train();o,p,t=model([x['text'] for x in rows]);gold=torch.tensor([x['operator'] for x in rows]);args=[]
  for x,tokens in zip(rows,t):args.append([next(i for i,(_,a,b) in enumerate(tokens) if a==x['spans'][2*h] and b==x['spans'][2*h+1]+1) for h in range(2)])
  args=torch.tensor(args);mask=torch.ones_like(args,dtype=torch.bool);mask[(gold==0)|(gold==6),1]=False
  loss=F.cross_entropy(o,gold)+F.cross_entropy(p.reshape(-1,p.shape[-1])[mask.reshape(-1)],args.reshape(-1)[mask.reshape(-1)])
  if step%10==0:
   exact=((o.argmax(-1)==gold)&((p.argmax(-1)==args)|~mask).all(-1)).sum().item();checks.append({'step':step,'exact':exact,'n':len(rows),'loss':float(loss.detach())});print(arm,checks[-1],flush=True)
  if step==50:break
  optimizer.zero_grad();loss.backward();assert torch.isfinite(loss) and all(x.grad is None or torch.isfinite(x.grad).all() for x in model.parameters());optimizer.step();assert all(torch.isfinite(x).all() for x in model.parameters())
  path=target/f'step_{step+1}.pt';tmp=path.with_suffix('.tmp');cp=torch.load(source,weights_only=True,map_location='cpu');cp.update(weights=model.trainable_state(),optimizer=optimizer.state_dict(),rng=r.getstate(),torch_rng=torch.get_rng_state(),step=step+1,source=str(source),diagnostic_only=True,context_frozen=arm=='frozen_context',optimizer_initialization='fresh_both_arms',last_batch=rows);torch.save(cp,tmp);tmp.replace(path)
 assert all(torch.equal(v,snapshot[k]) for k,v in model.memory.state_dict().items())
 report['arms'][arm]={'checks':checks,'base_bitwise_unchanged':True,'trainable_parameters':sum(p.numel() for p in model.parameters() if p.requires_grad)}
 (ROOT.parents[1]/'outputs/TSI_KONTEKST_ZDOLNOSC_DOPASOWANIA.json').write_text(json.dumps(report,indent=2),encoding='utf-8')
