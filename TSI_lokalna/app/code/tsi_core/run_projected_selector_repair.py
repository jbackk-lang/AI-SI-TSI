from pathlib import Path
import json,torch,random,hashlib
from torch.nn import functional as F
from language_selector import LanguageSelector
ROOT=Path(__file__).parent;STORE=ROOT/'artifacts/projected_selector_retention_repair';OUT=ROOT.parents[1]/'outputs/TSI_SELEKTOR_DANE_RETENCJA_POROWNANIE.json'
if STORE.exists() or OUT.exists():raise RuntimeError('Existing comparison; inspect before duplicate')
STORE.mkdir();torch.set_num_threads(1)
source=ROOT/'artifacts/projected_selector/step_50.pt';cp=torch.load(source,weights_only=True)
old=torch.load(ROOT/'artifacts/projected_selector_cache/cache.pt',weights_only=True);new=torch.load(ROOT/'artifacts/projected_selector_short_mining/features.pt',weights_only=True)
assert old['expert_paths']==new['expert_paths']==cp['expert_paths']
paths=cp['expert_paths'];shas=cp['expert_shas'];assert all(hashlib.sha256(Path(p).read_bytes()).hexdigest()==s for p,s in zip(paths,shas))
x=torch.cat([old['features'],new['features']]);correct=torch.cat([old['correct'],new['correct']]);rows=old['rows']+new['rows'];labels=(~correct[:,0]&correct[:,1]).long();usable=correct[:,0]^correct[:,1]
newtrain=torch.tensor([int(r['pair_id'].rsplit('_',1)[1])%5!=0 for r in new['rows']])
oldmask=torch.cat([old['training_mask'],torch.zeros(len(newtrain),dtype=torch.bool)]);augmask=torch.cat([old['training_mask'],newtrain]);held=~augmask
classes={arm:[(usable&mask&(labels==i)).nonzero().flatten() for i in range(2)] for arm,mask in [('control',oldmask),('augmented',augmask)]}
torch.set_rng_state(cp['torch_rng']);random.setstate(cp['rng']);uniform=[torch.rand(128) for _ in range(50)]
schedule={arm:[torch.cat([(u[:64]*len(c[0])).long().clamp(max=len(c[0])-1).apply_(lambda i:int(c[0][i])),(u[64:]*len(c[1])).long().clamp(max=len(c[1])-1).apply_(lambda i:int(c[1][i]))]) for u in uniform] for arm,c in classes.items()}
torch.save(dict(cache_features=x,correct=correct,rows=rows,training_masks=dict(control=oldmask,augmented=augmask),held=held,batch_ids=schedule,uniform_draws=uniform,expert_shas=shas),STORE/'schedule_cache.pt')
names={r['text'][a:b+1] for r,m in zip(rows,augmask.tolist()) if m for a,b in [r['spans'][:2],r['spans'][2:]]};heldnames={r['text'][a:b+1] for r,m in zip(rows,held.tolist()) if m for a,b in [r['spans'][:2],r['spans'][2:]]};assert not names&heldnames
(STORE/'training_names_seen.json').write_text(json.dumps(sorted(names)),encoding='utf-8')
def evaluate(choice):
 now=correct[torch.arange(len(x)),choice];base=correct[:,0];out={}
 for name,mask in [('original_train',oldmask),('new_train',augmask&~oldmask),('held_names',held)]:
  out[name]=dict(n=int(mask.sum()),source_exact=int(base[mask].sum()),exact=int(now[mask].sum()),lost=int((mask&base&~now).sum()),gained=int((mask&~base&now).sum()))
 return out
report=dict(scope='DATA-only gate retention repair. Identical source50 weights/FULL optimizer/RNG; equal balanced batch budgets with shared uniform draw schedule, different data intentional. Both expert/parser/core weights frozen. No TEST labels or test-frame/name training.',classes={k:[len(z) for z in v] for k,v in classes.items()},arms={})
for arm in ['control','augmented']:
 model=LanguageSelector(paths);model.gate.load_state_dict(cp['weights']);opt=torch.optim.AdamW(model.gate.parameters(),lr=.001);opt.load_state_dict(cp['optimizer']);torch.set_rng_state(cp['torch_rng']);random.setstate(cp['rng']);dest=STORE/arm;dest.mkdir()
 for offset,ids in enumerate(schedule[arm],1):
  step=50+offset;opt.zero_grad();loss=F.cross_entropy(model.gate(x[ids]),labels[ids]);assert torch.isfinite(loss);loss.backward();assert all(torch.isfinite(p.grad).all() for p in model.gate.parameters());opt.step();assert all(torch.isfinite(p).all() for p in model.gate.parameters())
  save=dict(model_kind='language_selector',weights=model.gate.state_dict(),optimizer=opt.state_dict(),step=step,next_index=offset,rng=random.getstate(),torch_rng=torch.get_rng_state(),expert_paths=paths,expert_shas=shas,base_sha=cp['base_sha'],source_gate=str(source),last_batch_ids=ids,schedule_file=str(STORE/'schedule_cache.pt'),optimizer_initialization='FULL source50 AdamW preserved BOTH; DATA only differs',loss=float(loss.detach()))
  path=dest/f'step_{step}.pt';tmp=path.with_suffix('.tmp');torch.save(save,tmp);tmp.replace(path)
 with torch.no_grad():z=model.gate(x);margin=z[:,1]-z[:,0];plain=margin>0
 mask=oldmask if arm=='control' else augmask;harm=mask&correct[:,0]&~correct[:,1];threshold=float(margin[harm].max())+1e-5
 choice=(margin>threshold).long();metrics=evaluate(choice);assert metrics['original_train']['lost']==0
 if arm=='augmented':assert metrics['new_train']['lost']==0
 with torch.no_grad():model.gate[-1].bias[1]-=threshold;assert torch.equal(model.gate(x).argmax(-1),choice)
 calibrated=dict(model_kind='language_selector',weights=model.gate.state_dict(),expert_paths=paths,expert_shas=shas,base_sha=cp['base_sha'],calibration_only=True,calibration_threshold=threshold,calibration_source=str(dest/'step_100.pt'),calibration_scope='TRAIN ONLY maximum old-only margin plus1e-5; held names not criterion',optimizer_resume_forbidden=True)
 tmp=dest/'calibrated.tmp';torch.save(calibrated,tmp);tmp.replace(dest/'calibrated.pt')
 report['arms'][arm]=dict(uncalibrated=evaluate(plain.long()),threshold=threshold,calibrated=metrics)
 OUT.write_text(json.dumps(report,ensure_ascii=False,indent=2),encoding='utf-8');print(arm,report['arms'][arm],flush=True)
assert all(hashlib.sha256(Path(p).read_bytes()).hexdigest()==s for p,s in zip(paths,shas))
