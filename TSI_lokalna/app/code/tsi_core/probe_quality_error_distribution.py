from pathlib import Path
import json,torch,collections
from parser_quality import ParserQuality
from language import LANGUAGE_OPERATORS
ROOT=Path(__file__).parent;torch.set_num_threads(1)
report_path=ROOT.parents[1]/'outputs/TSI_OCENA_JAKOSCI_REPREZENTATYWNOSC.json'
if report_path.exists():raise RuntimeError('Audit already exists')
model=ParserQuality.from_checkpoint(ROOT/'artifacts/parser_quality/confidence/calibrated.pt')
training=torch.load(ROOT/'artifacts/parser_quality/rows.pt',weights_only=True)
datasets={'training':training['rows'],'new_test':json.loads((ROOT/'artifacts/parser_quality_validation_frozen.json').read_text(encoding='utf-8')),'earlier_hard_test':json.loads((ROOT/'artifacts/lexical_broad_validation_frozen.json').read_text(encoding='utf-8'))}
report={'scope':'Read-only error distribution; exposed test gold diagnostic only, no training or threshold selection','datasets':{}}
for name,rows in datasets.items():
 stats={'n':len(rows),'errors':0,'operator_only':0,'arguments_only':0,'both':0,'errors_by_operator':{},'errors_by_group':{},'high_confidence_errors':0,'error_examples':[]}
 for start in range(0,len(rows),64):
  batch=rows[start:start+64];texts=[x.get('text',x.get('instruction')) for x in batch];features,(o,p,t)=model.features(texts)
  for j,row in enumerate(batch):
   op=row['operator'];op=LANGUAGE_OPERATORS[op] if isinstance(op,int) else op;count=1 if op in ['READ','NOT'] else 2
   expected=row.get('arguments')
   if expected is None:expected=[texts[j][row['spans'][h]:row['spans'][h+1]+1] for h in [0,2]]
   expected=expected[:count];actual=[t[j][int(i)][0] for i in p[j].argmax(-1)[:count]];got_op=LANGUAGE_OPERATORS[int(o[j].argmax())];op_ok=got_op==op;args_ok=actual==expected
   if not(op_ok and args_ok):
    stats['errors']+=1;kind='both' if not op_ok and not args_ok else 'operator_only' if not op_ok else 'arguments_only';stats[kind]+=1
    stats['errors_by_operator'][op]=stats['errors_by_operator'].get(op,0)+1;group=row.get('group','unspecified');stats['errors_by_group'][group]=stats['errors_by_group'].get(group,0)+1
    conf=min(float(o[j].softmax(-1).max()),float(p[j].softmax(-1).max(-1).values[:count].min()));stats['high_confidence_errors']+=int(conf>=.9)
    if len(stats['error_examples'])<12:stats['error_examples'].append({'text':texts[j],'expected_operator':op,'actual_operator':got_op,'expected_args':expected,'actual_args':actual,'confidence':conf})
 report['datasets'][name]=stats;print(name,{k:v for k,v in stats.items() if k!='error_examples'},flush=True)
report_path.write_text(json.dumps(report,ensure_ascii=False,indent=2),encoding='utf-8')
