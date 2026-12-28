from pathlib import Path
import json,torch
from language_selector import LanguageSelector
ROOT=Path(__file__).parent;torch.set_num_threads(1);rows=json.loads((ROOT/'artifacts/selector_quality_validation_frozen.json').read_text(encoding='utf-8'));model=LanguageSelector.from_checkpoint(ROOT/'artifacts/selector_class_balance/balanced_selection/step_400.pt');groups={};errors=[];perrow=[]
for begin in range(0,len(rows),64):
 batch=rows[begin:begin+64];_,outs=model.features([r['instruction'] for r in batch]);correct=[];parses=[]
 for o,p,t in outs:
  flags=[];parsed=[]
  for i,row in enumerate(batch):
   from language import LANGUAGE_OPERATORS
   op=LANGUAGE_OPERATORS[int(o[i].argmax())];count=1 if op in ['READ','NOT'] else 2;args=[t[i][int(k)][0] for k in p[i].argmax(-1)[:count]];expected=row['arguments'][:1] if row['operator'] in ['READ','NOT'] else row['arguments'];flags.append(op==row['operator'] and args==expected);parsed.append(dict(operator=op,arguments=args))
  correct.append(flags);parses.append(parsed)
 for i,row in enumerate(batch):
  g=groups.setdefault(row['group'],dict(n=0,source=0,specialist=0,either=0,both_wrong=0));g['n']+=1;a=correct[0][i];b=correct[1][i];g['source']+=a;g['specialist']+=b;g['either']+=a or b;g['both_wrong']+=not(a or b);perrow.append(dict(source_correct=a,specialist_correct=b))
  if not(a or b) and len(errors)<16:errors.append(dict(row=row,parses=[p[i] for p in parses]))
report=dict(groups=groups,n=len(rows),oracle_parse=sum(g['either'] for g in groups.values()),both_wrong=sum(g['both_wrong'] for g in groups.values()),perrow=perrow,error_examples=errors,scope='TEST GOLD diagnostic upper bound only; not an inference chooser or achieved accuracy')
(ROOT.parents[1]/'outputs/TSI_SELEKTOR_GRANICA_EKSPERTOW.json').write_text(json.dumps(report,ensure_ascii=False,indent=2),encoding='utf-8');print({k:v for k,v in report.items() if k not in ['groups','perrow','error_examples']},flush=True)
