from pathlib import Path
import torch,random,json
from torch.nn import functional as F
from system import TSISystem
from word_scaled_attention import WordScaledAttention
ROOT=Path(__file__).parent;STORE=ROOT/'artifacts/attention_scale';STORE.mkdir(exist_ok=True);torch.set_num_threads(1);r=random.Random(701938)
rows=[]
for directory in ['native_CE','branch_CE']:
 files=list((ROOT/'artifacts/word_attention_supervision'/directory).glob('step_*.pt'))
 for path in r.sample(files,20):rows.extend(torch.load(path,weights_only=True)['last_batch'])
pool=torch.load(ROOT/'artifacts/word_language_stabilization/frozen_pool.pt',weights_only=True)['batches']
for batch in r.sample(pool,20):rows.extend(batch)
torch.save(dict(rows=rows),STORE/'training_rows.pt');names=set()
for row in rows:names.update(row['text'][row['spans'][j]:row['spans'][j+1]+1] for j in [0,2])
(STORE/'training_names_seen.json').write_text(json.dumps(sorted(names),ensure_ascii=False),encoding='utf-8');report=dict(state='running',scope='ONE learned scale per source, all source weights frozen; operator TRAINING labels only, no test-selected alpha',arms={})
for arm in ['native_CE','branch_CE']:
 target=STORE/arm;target.mkdir(exist_ok=True)
 if list(target.glob('step_*.pt')):raise RuntimeError('Existing scale run; inspect before resume')
 source_path=ROOT/'artifacts/word_attention_supervision'/arm/'step_1700.pt';source=torch.load(source_path,weights_only=True);system=TSISystem(source_path);model=WordScaledAttention(system.reasoning.base.model);model.load_attention_source(source['weights']);model.eval()
 for name,p in model.named_parameters():p.requires_grad_(name=='log_branch_scale')
 snapshot={k:v.clone() for k,v in model.state_dict().items() if k!='log_branch_scale'};native=[];delta=[];gold=[];initial_equal=True
 with torch.no_grad():
  for begin in range(0,len(rows),64):
   batch=rows[begin:begin+64];texts=[row['text'] for row in batch];out,_,_=model(texts);old,_,_=system.language(texts);initial_equal &= torch.equal(out.argmax(-1),old.argmax(-1));native.append(model.context_states['native_operator']);delta.append(model.context_states['delta']);gold.extend(row['operator'] for row in batch)
 assert initial_equal;n=torch.cat(native);d=torch.cat(delta);g=torch.tensor(gold);torch.save(dict(native=n,delta=d,gold=g),target/'training_logits.pt');optimizer=torch.optim.AdamW([model.log_branch_scale],lr=.02,weight_decay=0);torch.set_rng_state(source['torch_rng']);teacher=(n+d).softmax(-1);correct=teacher.argmax(-1)==g;checks=[]
 for step in range(1,201):
  ids=torch.randint(0,len(n),(128,));scale=model.log_branch_scale.exp().clamp(.05,20);out=n[ids]+scale*d[ids];loss=F.cross_entropy(out,g[ids]);mask=correct[ids]
  if mask.any():loss+=.2*F.kl_div(out[mask].log_softmax(-1),teacher[ids][mask],reduction='batchmean')
  optimizer.zero_grad();assert torch.isfinite(loss);loss.backward();assert torch.isfinite(model.log_branch_scale.grad);optimizer.step();assert torch.isfinite(model.log_branch_scale)
  path=target/f'step_{step}.pt';tmp=path.with_suffix('.tmp');torch.save(dict(weights=model.trainable_state(),optimizer=optimizer.state_dict(),step=step,model_kind='word_scaled_attention',source=str(source_path),base_path=source['base_path'],base_sha=source['base_sha'],rng=r.getstate(),torch_rng=torch.get_rng_state(),trainable_parameters=1),tmp);tmp.replace(path)
  if step%50==0:checks.append(dict(step=step,scale=float(model.log_branch_scale.detach().exp().clamp(.05,20)),loss=float(loss.detach())));print(arm,checks[-1],flush=True)
 assert all(torch.equal(v,snapshot[k]) for k,v in model.state_dict().items() if k!='log_branch_scale');report['arms'][arm]=dict(checks=checks,initial_predictions_preserved=initial_equal,source_bitwise_unchanged=True);(ROOT.parents[1]/'outputs/TSI_UWAGA_KALIBRACJA_SILY.json').write_text(json.dumps(report,indent=2),encoding='utf-8')
report['state']='completed_requires_independent_validation';(ROOT.parents[1]/'outputs/TSI_UWAGA_KALIBRACJA_SILY.json').write_text(json.dumps(report,indent=2),encoding='utf-8')
