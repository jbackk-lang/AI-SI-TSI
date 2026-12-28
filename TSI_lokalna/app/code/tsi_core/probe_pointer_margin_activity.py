from pathlib import Path
import json,torch
from system import TSISystem
ROOT=Path(__file__).parent;torch.set_num_threads(1)
system=TSISystem(ROOT/'artifacts/word_attention_supervision/native_CE/step_1700.pt')
train=[]
for step in range(1701,1801,10):train.extend(torch.load(ROOT/f'artifacts/word_pointer_margin/control/step_{step}.pt',weights_only=True,map_location='cpu')['last_batch'])
fresh=json.loads((ROOT/'artifacts/pointer_margin_validation_frozen.json').read_text(encoding='utf-8'))
fresh=[r for r in fresh if r['group'].startswith('unseen')]
report={'scope':'Read-only training versus exposed fresh diagnostic; gold only for measurements','groups':{}}
for mode,rows in [('training',train),('fresh_new_frame',fresh)]:
 gaps=[];invalid=0
 with torch.no_grad():
  for start in range(0,len(rows),64):
   batch=rows[start:start+64];o,p,tokens=system.language([r.get('text',r.get('instruction')) for r in batch])
   for j,r in enumerate(batch):
    if mode=='training':
     arity=1 if r['operator'] in [0,6] else 2
     ids=[]
     for h in range(arity):
      a,b=r['spans'][2*h:2*h+2];ids.append(next(i for i,(_,x,y) in enumerate(tokens[j]) if x==a and y==b+1))
    else:
     arity=1 if r['operator'] in ['READ','NOT'] else 2
     ids=[next(i for i,(w,_,_) in enumerate(tokens[j]) if w==name) for name in r['arguments'][:arity]]
    for h,index in enumerate(ids):
     neg=p[j,h].clone();neg[index]=-1e4
     gaps.append(float(p[j,h,index]-neg.max()))
 report['groups'][mode]={'n':len(gaps),'wrong':sum(g<0 for g in gaps),'hinge_active_margin_point5':sum(g<.5 for g in gaps),'mean_gap':sum(gaps)/len(gaps)}
 print(mode,report['groups'][mode],flush=True)
(ROOT.parents[1]/'outputs/TSI_ARGUMENTY_MARGINES_AKTYWNOSC.json').write_text(json.dumps(report,indent=2),encoding='utf-8')
