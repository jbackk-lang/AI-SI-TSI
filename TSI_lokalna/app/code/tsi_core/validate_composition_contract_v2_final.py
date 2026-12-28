from pathlib import Path
import json,random,torch
from system import TSISystem
from word_relational_residual import WordRelationalResidual
from language import LANGUAGE_OPERATORS
ROOT=Path(__file__).parent;torch.set_num_threads(1);r=random.Random(682917435)
if (ROOT/'artifacts/composition_contract_v2_final_frozen.json').exists():raise RuntimeError('Fixture exists; inspect before duplicate run')
paths=[ROOT/'artifacts/best/word_operator_control_50.pt',ROOT/'artifacts/composition_contract_v2_training/protected/step_50.pt']
assert all(p.exists() for p in paths)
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
blocked=set()
for path in ROOT.glob('artifacts/**/training_names_seen.json'):blocked.update(json.loads(path.read_text(encoding='utf-8')))
for path in ROOT.glob('artifacts/**/*frozen.json'):
 data=json.loads(path.read_text(encoding='utf-8'))
 if not isinstance(data,list):continue
 for item in data:
  if not isinstance(item,dict):continue
  blocked.update(item[k] for k in ['a','b','query'] if isinstance(item.get(k),str));blocked.update(item.get('arguments',[]));blocked.update(item.get('queries',[]));blocked.update(n for n,v in item.get('facts',[]))
blocked.update(json.loads((ROOT/'artifacts/composition_contract_v2_corrected/blocked_names_before_training.json').read_text(encoding='utf-8')))
audit=json.loads((ROOT.parents[1]/'outputs/TSI_KOMPOZYCJA_KONTRAKT_V2_NAZWY.json').read_text(encoding='utf-8'));assert __import__('hashlib').sha256((ROOT/'artifacts/composition_contract_v2_corrected/partitions.json').read_bytes()).hexdigest()==audit['final_partition_sha']
rows=[];seen=set();abc='abcdefghijklmnopqrstuvwxyzABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789'
def fresh():
 for attempt in range(10000):
  n=''.join(r.choices(abc,k=r.choice([4,8,12])))
  if n not in blocked and n not in seen:seen.add(n);return n
 raise RuntimeError('Name generator exhausted')
partitions=json.loads((ROOT/'artifacts/composition_contract_v2_corrected/partitions.json').read_text(encoding='utf-8'))
for split in ['final_whole_combinations','final_new_lexicon']:
 for index,item in enumerate(partitions[split]):
  op=LANGUAGE_OPERATORS[item['operator']]
  for av in range(3):
   for bv in range(3):
    for order in range(2):
     left=fresh();right=fresh();facts=[(left,av),(right,bv)];facts=facts[::-1] if order else facts
     rows.append(dict(facts=facts,instruction=item['template'].format(a=left,b=right),operator=op,arguments=[left,left] if op in ['READ','NOT'] else [left,right],gold=ref(op,av,bv),group=split+'_template'+str(index)))
for op in LANGUAGE_OPERATORS:
 for av in range(3):
  for bv in range(3):
   for order in range(2):
    left=fresh();right=fresh();facts=[(left,av),(right,bv)];facts=facts[::-1] if order else facts
    rows.append(dict(facts=facts,instruction=templates[op].format(a=left,b=right),operator=op,arguments=[left,left] if op in ['READ','NOT'] else [left,right],gold=ref(op,av,bv),group='known_form'))
for op in ['AND','OR','XOR','IMPLIES','EQUIV']:
 for state in range(3):
  for repeat in range(4):
   name=fresh()
   for split in ['final_whole_combinations','final_new_lexicon']:
    item=next(x for x in partitions[split] if LANGUAGE_OPERATORS[x['operator']]==op)
    rows.append(dict(facts=[(name,state)],instruction=item['template'].format(a=name,b=name),operator=op,arguments=[name,name],gold=ref(op,state,state),group='valid_same_'+split))
(ROOT/'artifacts/composition_contract_v2_final_frozen.json').write_text(json.dumps(rows,ensure_ascii=False),encoding='utf-8')
report=dict(seed=682917435,fresh_names_disjoint=not bool(seen&blocked),arms={},limitations='predeclared final wholeframe and newwrapper partitions/all9statepairs/bothorders/freshnames; known126 plus same120; mixed3..12ASCII names only, not all Unicode/namefamilies; newwrapper vocabulary distinct from TRAIN wrappers but historical word novelty not proven; newwholeforms/partialknownwords; screening not final readiness; new fullnames and newly constructed wrapper phrases, historical wholeframe lineage not exhaustively audited')
for path in paths:
 system=TSISystem(paths[0])
 if path!=paths[0]:
  cp=torch.load(path,weights_only=True);assert cp['source_sha']==__import__('hashlib').sha256(paths[0].read_bytes()).hexdigest();
  if cp['model_kind']=='word_relational_residual':
   m=WordRelationalResidual(system.language.memory);m.load_trainable_state(cp['weights']);m.relational_enabled=cp['relational_enabled'];m.eval();system.language=m
  else:system=TSISystem(path)
 groups={};answers=[];semantic=[];errors=[];parsed_rows=[]
 for begin in range(0,len(rows),64):parsed_rows.extend(system.language.interpret_batch([x['instruction'] for x in rows[begin:begin+64]]))
 for row_index,row in enumerate(rows):
  if row_index%300==0:print(str(path),row_index,len(rows),flush=True)
  g=groups.setdefault(row['group'],dict(n=0,operator=0,arguments=0,exact_parse=0,answer=0,errors=0));g['n']+=1
  try:
   out=system.answer_parsed(row['facts'],parsed_rows[row_index]);parsed=out['parsed'];o=parsed['operator']==row['operator'];a=parsed['arguments']==(row['arguments'][:1] if row['operator'] in ['READ','NOT'] else row['arguments']);answer=['prawda','fałsz','nieznane'].index(out['answer']);g['operator']+=o;g['arguments']+=a;g['exact_parse']+=o and a;g['answer']+=answer==row['gold'];answers.append(answer);semantic.append(bool(o and a and answer==row['gold']))
   if not(o and a) and len(errors)<12:errors.append(dict(row=row,result=out))
  except ValueError as e:g['errors']+=1;answers.append(-1);semantic.append(False);errors.append(dict(row=row,error=str(e)))
 report['arms'][str(path)]=dict(groups=groups,answers=answers,semantic_correct=semantic,error_examples=errors)
baseline=next(iter(report['arms'].values()))['answers']
baseline_semantic=next(iter(report['arms'].values()))['semantic_correct']
for arm in report['arms'].values():arm['lost']=sum(b==row['gold'] and c!=row['gold'] for b,c,row in zip(baseline,arm['answers'],rows));arm['gained']=sum(b!=row['gold'] and c==row['gold'] for b,c,row in zip(baseline,arm['answers'],rows))
for arm in report['arms'].values():
 arm['lost_semantic_correct']=sum(b and not c for b,c in zip(baseline_semantic,arm['semantic_correct']))
 arm['gained_semantic_correct']=sum(not b and c for b,c in zip(baseline_semantic,arm['semantic_correct']))
(ROOT.parents[1]/'outputs/TSI_KOMPOZYCJA_KONTRAKT_V2_FINAL.json').write_text(json.dumps(report,ensure_ascii=False,indent=2),encoding='utf-8');print(json.dumps({k:dict(groups=v['groups'],lost=v['lost'],gained=v['gained']) for k,v in report['arms'].items()}),flush=True)
