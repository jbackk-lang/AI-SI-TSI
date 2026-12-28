from pathlib import Path
import torch,json
from language import LANGUAGE_OPERATORS
from parser_quality import ParserQuality
ROOT=Path(__file__).parent;torch.set_num_threads(1)
output=ROOT.parents[1]/'outputs/TSI_OCENA_JAKOSCI_TRUDNE_RAMY_RETENCJA.json'
if output.exists():raise RuntimeError('Already completed; inspect report')
rows=json.loads((ROOT/'artifacts/lexical_broad_validation_frozen.json').read_text(encoding='utf-8'))
report={'rows':len(rows),'scope':'Exposed earlier hard fixture: diagnostic retention only; frozen thresholds, no TEST training/calibration; rejection not logical unknown or correct answer','arms':{}}
for mode in ['source','expanded']:
 path=ROOT/'artifacts/parser_quality/context/calibrated.pt' if mode=='source' else ROOT/'artifacts/parser_quality_data_comparison'/mode/'calibrated.pt'
 model=ParserQuality.from_checkpoint(path);groups={}
 for start in range(0,len(rows),64):
  batch=rows[start:start+64];features,(o,p,t)=model.features([x['instruction'] for x in batch]);scores=model.judge(features).softmax(-1)[:,1].detach()
  for j,row in enumerate(batch):
   count=1 if row['operator'] in ['READ','NOT'] else 2
   actual=[t[j][int(i)][0] for i in p[j].argmax(-1)[:count]]
   correct=int(o[j].argmax())==LANGUAGE_OPERATORS.index(row['operator']) and actual==row['arguments'][:count]
   accepted=model.threshold is not None and float(scores[j])>=model.threshold
   g=groups.setdefault(row['group'],dict(n=0,parse_correct=0,accepted=0,accepted_correct=0,false_acceptance=0,correct_rejected=0))
   g['n']+=1;g['parse_correct']+=int(correct);g['accepted']+=int(accepted);g['accepted_correct']+=int(accepted and correct);g['false_acceptance']+=int(accepted and not correct);g['correct_rejected']+=int(not accepted and correct)
  if start%320==0:print(mode,start,len(rows),flush=True)
 for g in groups.values():g['precision']=g['accepted_correct']/g['accepted'] if g['accepted'] else None;g['coverage']=g['accepted']/g['n']
 report['arms'][mode]={'threshold':model.threshold,'groups':groups}
 (ROOT.parents[1]/'outputs/TSI_OCENA_JAKOSCI_TRUDNE_RAMY_RETENCJA.json').write_text(json.dumps(report,indent=2,ensure_ascii=False),encoding='utf-8')
print(json.dumps(report,ensure_ascii=False),flush=True)
