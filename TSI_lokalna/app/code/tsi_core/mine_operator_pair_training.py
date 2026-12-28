from pathlib import Path
import json,random,torch
from system import TSISystem
from language import LANGUAGE_OPERATORS
ROOT=Path(__file__).parent;torch.set_num_threads(1);r=random.Random(837192645)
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



import string,collections
store=ROOT/'artifacts/operator_pair_training';store.mkdir(exist_ok=True)
if (store/'rows.pt').exists():raise RuntimeError('Dataset exists')
def family_name(family,right=False):
 for attempt in range(10000):
  if family=='numbered':n='symbol'+str(r.randrange(100000,999999))
  elif family=='polish':n=r.choice(['źródło','pamięć','węzeł'])+str(r.randrange(100000,999999))
  else:n=''.join(r.choices(abc,k=12 if family=='long' or (family=='different_length' and right) else 3))
  if n not in seen and n not in blocked:seen.add(n);return n
 raise RuntimeError('Names exhausted')
for family in ['short','long','numbered','polish','different_length']:
 for pair in range(12):
  a=family_name(family);b=family_name(family,True)
  for op in LANGUAGE_OPERATORS:
   for group,template,actual_b in [('plain',templates[op],b),('context','Dla tych wartości ustal '+bodies[op]+' i podaj wynik.',b),('new_context','Oceniając zapisane dane rozstrzygnij '+bodies[op]+' oraz zapisz rezultat.',b),('same_args',templates[op],a)]:
    parts=[];spans=[];length=0
    for literal,key,fmt,conv in string.Formatter().parse(template):
     parts.append(literal);length+=len(literal)
     if key is not None:
      value=a if key=='a' else actual_b;spans.extend([length,length+len(value)-1]);parts.append(value);length+=len(value)
    if len(spans)==2:spans=spans*2
    rows.append({'text':''.join(parts),'operator':LANGUAGE_OPERATORS.index(op),'spans':spans,'family':family,'group':group,'pair_id':family+'_'+str(pair),'frame_id':template})
model=TSISystem(ROOT/'artifacts/best/word_argument_control_50.pt').language;groups={};errors=[];opcorrect=[];parsecorrect=[]
for start in range(0,len(rows),64):
 batch=rows[start:start+64];ps=model.interpret_batch([x['text'] for x in batch])
 for row,p in zip(batch,ps):
  op=LANGUAGE_OPERATORS[row['operator']];count=1 if op in ['READ','NOT'] else 2;args=[row['text'][row['spans'][h]:row['spans'][h+1]+1] for h in [0,2]][:count];o=p['operator']==op;a=p['arguments']==args;opcorrect.append(o);parsecorrect.append(o and a);key=row['family']+'_'+row['group'];g=groups.setdefault(key,{'n':0,'operator':0,'arguments':0,'exact':0});g['n']+=1;g['operator']+=int(o);g['arguments']+=int(a);g['exact']+=int(o and a)
  if not o:errors.append({'TRAINrow':row,'predicted':p})
tmp=store/'rows.tmp';torch.save({'rows':rows,'operator_correct':torch.tensor(opcorrect),'parse_correct':torch.tensor(parsecorrect),'scope':'NEW TRAIN ONLY matched namepairs all7ops, reference labels generator not TESTgold'},tmp);tmp.replace(store/'rows.pt');(store/'training_names_seen.json').write_text(json.dumps(sorted(seen),ensure_ascii=False),encoding='utf-8')
confusion=collections.Counter((LANGUAGE_OPERATORS[x['TRAINrow']['operator']],x['predicted']['operator']) for x in errors)
report={'scope':'New TRAIN mining, same names across all7operators/four forms, not finaltest; no modelupdates','rows':len(rows),'operator_correct':sum(opcorrect),'parse_correct':sum(parsecorrect),'groups':groups,'confusion':{' -> '.join(k):v for k,v in confusion.items()},'operator_error_examples':errors,'fresh_names_disjoint':not bool(seen&blocked)}
(ROOT.parents[1]/'outputs/TSI_OPERATORY_PARY_NOWE_DANE.json').write_text(json.dumps(report,ensure_ascii=False,indent=2),encoding='utf-8');print({k:v for k,v in report.items() if k not in ['groups','operator_error_examples']},flush=True)
