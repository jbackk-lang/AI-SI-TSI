from pathlib import Path
import json,torch,hashlib
from language_selector import LanguageSelector
ROOT=Path(__file__).parent;STORE=ROOT/'artifacts/projected_selector_cache';OUT=ROOT.parents[1]/'outputs/TSI_KONTEKST_EKSPERCI_TRENING.json'
if STORE.exists() or OUT.exists():raise RuntimeError('Existing cache; inspect before duplicate')
STORE.mkdir();torch.set_num_threads(1)
paths=[ROOT/'artifacts/best/word_operator_control_50.pt',ROOT/'artifacts/context_gradient_projection/projected/step_20.pt'];model=LanguageSelector(paths);shas=[hashlib.sha256(p.read_bytes()).hexdigest() for p in paths]
rows=[];held=[]
for group,path in [('clean','context_components_clean_training'),('footer','footer_contrast_training'),('natural','natural_context_position_training')]:
 for r in torch.load(ROOT/'artifacts'/path/'rows.pt',weights_only=True)['rows']:
  item=dict(r,audit_group=group)
  (held if group=='natural' and int(r['pair_id'].rsplit('_',1)[1])<2 else rows).append(item)
features=[];flags=[];counts={}
allrows=rows+held
for begin in range(0,len(allrows),64):
 batch=allrows[begin:begin+64];x,outputs=model.features([r['text'] for r in batch]);features.append(x);pairs=[]
 for o,p,t in outputs:
  correct=[]
  for j,r in enumerate(batch):
   arity=1 if r['operator'] in [0,6] else 2;expected=[r['text'][a:b+1] for a,b in [r['spans'][:2],r['spans'][2:]]][:arity];actual=[t[j][i][0] for i in p[j].argmax(-1).tolist()[:arity]]
   correct.append(int(o[j].argmax())==r['operator'] and actual==expected)
  pairs.append(correct)
 for j,r in enumerate(batch):
  flag=(pairs[0][j],pairs[1][j]);flags.append(flag)
  group=r['audit_group']+('_held_names' if begin+j>=len(rows) else '_train')
  g=counts.setdefault(group,dict(n=0,old_only=0,new_only=0,both_correct=0,both_wrong=0));g['n']+=1
  key='both_correct' if all(flag) else 'both_wrong' if not any(flag) else 'old_only' if flag[0] else 'new_only';g[key]+=1
x=torch.cat(features);correct=torch.tensor(flags);usable=correct[:,0]^correct[:,1];labels=(~correct[:,0]&correct[:,1]).long();trainmask=torch.arange(len(allrows))<len(rows)
assert torch.isfinite(x).all()
torch.save(dict(features=x,correct=correct,targets=labels,usable=usable,training_mask=trainmask,rows=allrows,expert_paths=list(map(str,paths)),expert_shas=shas,base_sha=model.systems[0].reasoning.base.checkpoint_sha256),STORE/'cache.pt')
names={r['text'][a:b+1] for r in rows for a,b in [r['spans'][:2],r['spans'][2:]]};heldnames={r['text'][a:b+1] for r in held for a,b in [r['spans'][:2],r['spans'][2:]]};assert not names&heldnames
(STORE/'training_names_seen.json').write_text(json.dumps(sorted(names)),encoding='utf-8')
assert all(hashlib.sha256(p.read_bytes()).hexdigest()==sha for p,sha in zip(paths,shas))
report=dict(scope='TRAIN-only expert complementarity/cache, no gate trained, no oracle routing at inference. Held natural names disjoint; frame families same, not final independent sample.',expert_paths=list(map(str,paths)),expert_shas=shas,counts=counts,train_exclusive_old=int((usable&trainmask&(labels==0)).sum()),train_exclusive_new=int((usable&trainmask&(labels==1)).sum()),bothwrong_ignored_for_gate_not_repaired=True)
OUT.write_text(json.dumps(report,ensure_ascii=False,indent=2),encoding='utf-8');print(json.dumps(report),flush=True)
