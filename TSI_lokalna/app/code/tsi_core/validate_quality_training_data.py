from pathlib import Path
import json,random,torch
from system import TSISystem
from language import LANGUAGE_OPERATORS
ROOT=Path(__file__).parent;torch.set_num_threads(1);r=random.Random(482719365)
paths=[ROOT/'artifacts/word_frame_curriculum/balanced_frames/step_1900.pt',ROOT/'artifacts/word_lexical_comparison/lexical/step_1950.pt']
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
rows=[];seen=set();abc='abcdefghijklmnopqrstuvwxyzABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789'
def fresh():
 for attempt in range(10000):
  n=''.join(r.choices(abc,k=r.choice([4,8,12])))
  if n not in blocked and n not in seen:seen.add(n);return n
 raise RuntimeError('Name generator exhausted')
for op in LANGUAGE_OPERATORS:
 for a in range(3):
  for b in range(3):
   for sample in range(10):
    family=sample//2
    def family_name(is_right=False):
     for attempt in range(10000):
      if family==2:n='symbol'+str(r.randrange(100000,999999))
      elif family==3:n=r.choice(['źródło','pamięć','węzeł'])+str(r.randrange(100000,999999))
      else:n=''.join(r.choices(abc,k=12 if family==1 or (family==4 and is_right) else 3))
      if n not in blocked and n not in seen:seen.add(n);return n
     raise RuntimeError('Name generator exhausted')
    left=family_name();right=family_name(True);facts=[(left,a),(right,b)];facts=list(reversed(facts)) if sample%2 else facts
    for group,template in [('known_form',templates[op]),('distractor_seen_words_new_names','Na podstawie pamięci, proszę rozstrzygnij '+bodies[op]+' i podaj wynik.'),('unseen_distractor_combination','Biorąc pod uwagę zawartość pamięci, określ '+bodies[op]+' i zakończ podaniem wyniku.')]:
     rows.append(dict(facts=facts,instruction=template.format(a=left,b=right),operator=op,arguments=[left,left] if op in ['READ','NOT'] else [left,right],gold=ref(op,a,b),group=group+'_family'+str(family)))

from parser_quality import ParserQuality
for op in ['AND','OR','XOR','IMPLIES','EQUIV']:
 for j in range(24):
  name=fresh();state=j%3
  rows.append(dict(facts=[(name,state)],instruction=templates[op].format(a=name,b=name),operator=op,arguments=[name,name],gold=ref(op,state,state),group='valid_same_arguments'))
fixture=ROOT/'artifacts/parser_quality_data_validation_frozen.json'
if fixture.exists():raise RuntimeError('Already generated; inspect before rerun')
fixture.write_text(json.dumps(rows,ensure_ascii=False),encoding='utf-8')
report={'seed':482719365,'rows':len(rows),'fresh_names_disjoint':not bool(seen&blocked),'scope':'Fixed thresholds from TRAIN validation; new full names and whole frame, partial known words. Rejection is not a correct answer or logical unknown.','arms':{}}
for mode in ['source','control','expanded']:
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
 (ROOT.parents[1]/'outputs/TSI_OCENA_JAKOSCI_NOWE_DANE_SWIEZY_TEST.json').write_text(json.dumps(report,indent=2,ensure_ascii=False),encoding='utf-8')
print(json.dumps(report,ensure_ascii=False),flush=True)
