from pathlib import Path
import json,random,torch
from system import TSISystem
from language_selector import LanguageSelector
from language import LANGUAGE_OPERATORS
ROOT=Path(__file__).parent;torch.set_num_threads(1);r=random.Random(628193745)
paths=[ROOT/'artifacts/selector_class_balance/balanced_selection/step_400.pt',ROOT/'artifacts/selector_quality_comparison/preference_control/step_500.pt',ROOT/'artifacts/selector_quality_comparison/quality_scores/step_500.pt']
templates={'READ':'Podaj wartość {a}.','NOT':'Podaj negację {a}.','AND':'Oblicz {a} i {b}.','OR':'Oblicz {a} lub {b}.','XOR':'Oblicz {a} albo {b}.','IMPLIES':'Jeżeli {a}, to {b}.','EQUIV':'Podaj równoważność {a} i {b}.'}
bodies={'READ':'wartość {a}','NOT':'negację {a}','AND':'{a} oraz {b}','OR':'{a} lub {b}','XOR':'{a} albo {b}','IMPLIES':'jeśli {a}, to {b}','EQUIV':'równoważność {a} i {b}'}
def ref(op,a,b):
 if op=='READ':return a
 if op=='NOT':return [1,0,2][a]
 if op=='AND':return 1 if 1 in [a,b] else 2 if 2 in [a,b] else 0
 if op=='OR':return 0 if 0 in [a,b] else 2 if 2 in [a,b] else 1
 if op=='IMPLIES':return ref('OR',ref('NOT',a,b),b)
 xor=2 if 2 in [a,b] else int(a==b)
 return xor if op=='XOR' else [1,0,2][xor]
rows=json.loads((ROOT/'artifacts/selector_quality_validation_frozen.json').read_text(encoding='utf-8'))
seen=set();blocked=set()
report=dict(seed=628193745,fresh_names_disjoint=True,fixture_reused_from_original_generator=True,arms={},limitations='Single-operation instruction; facts externally structured; test now diagnostic for future training')
for path in paths:
 system=LanguageSelector.from_checkpoint(path);groups={};answers=[];semantic=[];errors=[];parsed_rows=[]
 for begin in range(0,len(rows),64):parsed_rows.extend(system.interpret_batch([x['instruction'] for x in rows[begin:begin+64]]))
 for row_index,row in enumerate(rows):
  if row_index%200==0:print(str(path),row_index,len(rows),flush=True)
  g=groups.setdefault(row['group'],dict(n=0,operator=0,arguments=0,exact_parse=0,answer=0,errors=0));g['n']+=1
  try:
   out=system.answer_parsed(row['facts'],parsed_rows[row_index]);parsed=out['parsed'];o=parsed['operator']==row['operator'];a=parsed['arguments']==(row['arguments'][:1] if row['operator'] in ['READ','NOT'] else row['arguments']);answer=['prawda','fałsz','nieznane'].index(out['answer']);g['operator']+=o;g['arguments']+=a;g['exact_parse']+=o and a;g['answer']+=answer==row['gold'];answers.append(answer);semantic.append(bool(o and a and answer==row['gold']))
   if not(o and a) and len(errors)<12:errors.append(dict(row=row,result=out))
  except ValueError as e:g['errors']+=1;answers.append(-1);semantic.append(False);errors.append(dict(row=row,error=str(e)))
 report['arms'][str(path)]=dict(groups=groups,answers=answers,semantic_correct=semantic,error_examples=errors)
 (ROOT.parents[1]/'outputs/TSI_SELEKTOR_OCENA_POSTEP.json').write_text(json.dumps(report,ensure_ascii=False,indent=2),encoding='utf-8')
baseline=next(iter(report['arms'].values()))['answers']
baseline_semantic=next(iter(report['arms'].values()))['semantic_correct']
for arm in report['arms'].values():arm['lost']=sum(b==row['gold'] and c!=row['gold'] for b,c,row in zip(baseline,arm['answers'],rows));arm['gained']=sum(b!=row['gold'] and c==row['gold'] for b,c,row in zip(baseline,arm['answers'],rows))
for arm in report['arms'].values():
 arm['lost_semantic_correct']=sum(b and not c for b,c in zip(baseline_semantic,arm['semantic_correct']))
 arm['gained_semantic_correct']=sum(not b and c for b,c in zip(baseline_semantic,arm['semantic_correct']))
(ROOT.parents[1]/'outputs/TSI_SELEKTOR_OCENA_SWIEZY_TEST.json').write_text(json.dumps(report,ensure_ascii=False,indent=2),encoding='utf-8');print(json.dumps({k:dict(groups=v['groups'],lost=v['lost'],gained=v['gained']) for k,v in report['arms'].items()}),flush=True)
