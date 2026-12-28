from pathlib import Path
import json,torch
from tsi import TSI
from network import collate
ROOT=Path(__file__).parent;torch.set_num_threads(1)
rows=[]
for name in ['holdout_frozen.json','independent_frozen.json','readiness_frozen.json','multifact_final_frozen.json','consolidation_fresh_frozen.json']:
 rows+=json.loads((ROOT/'artifacts'/name).read_text())
models=[TSI(ROOT/'artifacts/best/near_absence_175.pt').model,TSI(ROOT/'artifacts/absence_variant_curriculum/step_125.pt').model]
predictions=[]
with torch.inference_mode():
 for model in models:
  p=[]
  for i in range(0,len(rows),64):p+=model(*collate(rows[i:i+64]))[0].argmax(-1).tolist()
  predictions.append(p)
groups={};lost=[];gained=[]
for row,b,c in zip(rows,*predictions):
 present=any(n==row['query'] for n,v in row['facts']);g=groups.setdefault('present' if present else 'absent',dict(n=0,base=0,candidate=0,lost=0,gained=0));g['n']+=1;g['base']+=b==row['target'];g['candidate']+=c==row['target']
 if b==row['target'] and c!=row['target']:g['lost']+=1;lost.append(dict(row=row,base=b,candidate=c))
 if b!=row['target'] and c==row['target']:g['gained']+=1;gained.append(dict(row=row,base=b,candidate=c))
report=dict(groups=groups,lost_examples=lost,gained_examples=gained,source_preserved=True,candidate_deployed=False)
(ROOT.parents[1]/'outputs/TSI_VARIANTY_REGRESJA_DIAGNOZA.json').write_text(json.dumps(report,ensure_ascii=False,indent=2),encoding='utf-8')
print(json.dumps(groups),flush=True)
