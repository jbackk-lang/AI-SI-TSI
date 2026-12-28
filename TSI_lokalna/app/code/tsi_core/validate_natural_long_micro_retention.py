from pathlib import Path
import json,torch
from system import TSISystem
ROOT=Path(__file__).parent;torch.set_num_threads(1);OUT=ROOT.parents[1]/'outputs/TSI_NATURALNY_DLUGI_MIKRO_RETENCJA.json'
if OUT.exists():raise RuntimeError('Existing completed report')
rows=[]
for group,path in [('clean_components','context_components_clean_training'),('old_footer','footer_contrast_training'),('natural_intro','natural_context_position_training')]:
 for r in torch.load(ROOT/'artifacts'/path/'rows.pt',weights_only=True)['rows']:rows.append(dict(r,audit_group=group))
paths=[ROOT/'artifacts/best/word_operator_control_50.pt']+[ROOT/'artifacts/natural_long_fit_probe'/a/'step_30.pt' for a in ['native_heads','context_only']]
report=dict(scope='Readonly TRAIN retention of diagnostic micro-checkpoints ONLY, NEVER DEPLOY. Natural_intro includes microtraining; other pools also training, NOT strict new heldout.',arms={})
baseline=None
for path in paths:
 model=TSISystem(path).language;flags=[];groups={}
 with torch.no_grad():
  for begin in range(0,len(rows),64):
   batch=rows[begin:begin+64];o,p,t=model([r['text'] for r in batch])
   for j,r in enumerate(batch):
    ids=[]
    for a,b in [r['spans'][:2],r['spans'][2:]]:ids.append(next(i for i,(_,x,y) in enumerate(t[j]) if x==a and y==b+1))
    arity=1 if r['operator'] in [0,6] else 2;oc=int(o[j].argmax())==r['operator'];ac=p[j].argmax(-1)[:arity].tolist()==ids[:arity];ok=oc and ac;idx=len(flags);flags.append(ok)
    g=groups.setdefault(r['audit_group'],dict(n=0,exact=0,lost=0,gained=0,operator=0,arguments=0));g['n']+=1;g['exact']+=ok;g['operator']+=oc;g['arguments']+=ac
    if baseline is not None:g['lost']+=baseline[idx] and not ok;g['gained']+=not baseline[idx] and ok
 if baseline is None:baseline=flags
 report['arms'][str(path)]=dict(groups=groups,correct=flags)
 OUT.write_text(json.dumps(report,ensure_ascii=False,indent=2),encoding='utf-8')
 print(str(path),groups,flush=True)
