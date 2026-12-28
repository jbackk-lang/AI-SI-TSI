from pathlib import Path
import torch,json
from system import TSISystem
from language import LANGUAGE_OPERATORS
ROOT=Path(__file__).parent;torch.set_num_threads(1)
rows=json.loads((ROOT/'artifacts/lexical_broad_validation_frozen.json').read_text(encoding='utf-8'));model=TSISystem(ROOT/'artifacts/best/word_lexical_1950.pt').language
values={'correct':[],'wrong':[]};examples=[]
with torch.no_grad():
 for start in range(0,len(rows),64):
  batch=rows[start:start+64];o,p,t=model([x['instruction'] for x in batch]);opprob=o.softmax(-1);argprob=p.softmax(-1)
  for j,row in enumerate(batch):
   op=LANGUAGE_OPERATORS[int(o[j].argmax())];count=1 if op in ['READ','NOT'] else 2;ids=p[j].argmax(-1).tolist()[:count];args=[t[j][i][0] for i in ids]
   correct=op==row['operator'] and args==(row['arguments'][:1] if row['operator'] in ['READ','NOT'] else row['arguments'])
   om=float(opprob[j].max());am=float(argprob[j,:count].max(-1).values.min());values['correct' if correct else 'wrong'].append([om,am,min(om,am)])
   if not correct and min(om,am)>.9 and len(examples)<10:examples.append({'text':row['instruction'],'predicted_operator':op,'predicted_arguments':args,'operator_confidence':om,'argument_confidence':am})
report={'scope':'Read-only exposed fixture confidence diagnostic; probabilities are NOT calibrated correctness; NO threshold selected for inference','groups':{g:{'n':len(v),'mean_operator_confidence':sum(x[0] for x in v)/len(v),'mean_min_argument_confidence':sum(x[1] for x in v)/len(v),'mean_joint_min':sum(x[2] for x in v)/len(v),'joint_above_point9':sum(x[2]>.9 for x in v)} for g,v in values.items()},'high_confidence_error_examples':examples}
(ROOT.parents[1]/'outputs/TSI_PARSER_PEWNOSC_DIAGNOZA.json').write_text(json.dumps(report,ensure_ascii=False,indent=2),encoding='utf-8');print(report['groups'],flush=True)
