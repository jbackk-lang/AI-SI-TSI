from pathlib import Path
import json,torch,random,hashlib
from torch.nn import functional as F
from language_selector import LanguageSelector
ROOT=Path(__file__).parent;STORE=ROOT/'artifacts/projected_selector';OUT=ROOT.parents[1]/'outputs/TSI_KONTEKST_SELEKTOR_NAUKA.json'
if STORE.exists() or OUT.exists():raise RuntimeError('Existing selector run; inspect before resume')
STORE.mkdir();torch.set_num_threads(1);torch.manual_seed(487192);random.seed(487192)
cachepath=ROOT/'artifacts/projected_selector_cache/cache.pt';cache=torch.load(cachepath,weights_only=True)
paths=cache['expert_paths'];shas=cache['expert_shas'];assert all(hashlib.sha256(Path(p).read_bytes()).hexdigest()==s for p,s in zip(paths,shas))
model=LanguageSelector(paths);x=cache['features'];labels=cache['targets'];mask=cache['usable']&cache['training_mask']
classes=[(mask&(labels==i)).nonzero().flatten() for i in range(2)];assert min(map(len,classes))>=20
assert bool((model.gate(x).argmax(-1)==0).all()) # Exact old-expert choice at initialization.
opt=torch.optim.AdamW(model.gate.parameters(),lr=.001);schedule=[torch.cat([c[torch.randint(0,len(c),(64,))] for c in classes]) for _ in range(50)]
torch.save(dict(batch_ids=schedule,cache_file=str(cachepath),expert_shas=shas),STORE/'schedule.pt')
names=json.loads((ROOT/'artifacts/projected_selector_cache/training_names_seen.json').read_text(encoding='utf-8'));(STORE/'training_names_seen.json').write_text(json.dumps(names),encoding='utf-8')
def evaluate():
 with torch.no_grad():choice=model.gate(x).argmax(-1)
 actual=cache['correct'][torch.arange(len(x)),choice];base=cache['correct'][:,0];result={}
 for group,select in [('train',cache['training_mask']),('held_names',~cache['training_mask'])]:
  eligible=select&cache['usable'];result[group]=dict(n=int(select.sum()),exact=int(actual[select].sum()),source_exact=int(base[select].sum()),lost=int((select&base&~actual).sum()),gained=int((select&~base&actual).sum()),eligible_selection_correct=int((choice[eligible]==labels[eligible]).sum()),eligible_n=int(eligible.sum()))
 return result
report=dict(scope='Gate-only training on144 exclusive-correct TRAIN cases31old/113new, balanced. Both-correct and both-wrong ignored; cannot repair both-wrong. Held names within TRAIN corpus not final heldout. Initial oldexpert choice preserved, not learned success.',expert_paths=paths,expert_shas=shas,base_sha=cache['base_sha'],gate_parameters=17986,checks=[dict(step=0,metrics=evaluate())])
for step,ids in enumerate(schedule,1):
 opt.zero_grad();loss=F.cross_entropy(model.gate(x[ids]),labels[ids]);assert torch.isfinite(loss);loss.backward();assert all(torch.isfinite(p.grad).all() for p in model.gate.parameters());opt.step();assert all(torch.isfinite(p).all() for p in model.gate.parameters())
 cp=dict(model_kind='language_selector',weights=model.gate.state_dict(),optimizer=opt.state_dict(),step=step,next_index=step,rng=random.getstate(),torch_rng=torch.get_rng_state(),expert_paths=paths,expert_shas=shas,base_sha=cache['base_sha'],last_batch_ids=ids,schedule_file=str(STORE/'schedule.pt'),cache_file=str(cachepath),optimizer_initialization='fresh new gate only; experts untouched',loss=float(loss.detach()))
 p=STORE/f'step_{step}.pt';tmp=p.with_suffix('.tmp');torch.save(cp,tmp);tmp.replace(p)
 if step%25==0:report['checks'].append(dict(step=step,metrics=evaluate(),loss=float(loss.detach())));print(report['checks'][-1],flush=True)
assert all(hashlib.sha256(Path(p).read_bytes()).hexdigest()==s for p,s in zip(paths,shas))
report['state']='completed_requires_fresh_validation';OUT.write_text(json.dumps(report,ensure_ascii=False,indent=2),encoding='utf-8')
