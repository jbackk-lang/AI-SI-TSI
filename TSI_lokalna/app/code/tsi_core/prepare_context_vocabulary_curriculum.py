from pathlib import Path
import json,random,torch
from system import TSISystem
from language import LANGUAGE_OPERATORS
ROOT=Path(__file__).parent;torch.set_num_threads(1);r=random.Random(673819254)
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


import string
store=ROOT/'artifacts/context_vocabulary_curriculum';store.mkdir(exist_ok=True)
if (store/'rows.pt').exists():raise RuntimeError('Curriculum exists')
prefixes=['Na podstawie pamięci ustal ','Dla tych danych określ ','Z podanych faktów podaj ','W ramach bieżącego zestawienia rozpoznaj ','Rozważając aktualną zawartość, wyznacz ','Posługując się zapisem, rozstrzygnij ']
footers=[' i podaj wynik.',' oraz wypisz odpowiedź.',' bez zmiany faktów.','; następnie sformułuj zwięzłą odpowiedź.','; zakończ krótkim przedstawieniem rezultatu.','; po analizie zapisz rozstrzygnięcie.']
for op in LANGUAGE_OPERATORS:
 for pair in range(4):
  a=fresh();b=fresh()
  for pi,prefix in enumerate(prefixes):
   for fi,footer in enumerate(footers):
    template=prefix+bodies[op]+footer;parts=[];spans=[];length=0
    for literal,key,fmt,conv in string.Formatter().parse(template):
     parts.append(literal);length+=len(literal)
     if key is not None:
      value=a if key=='a' else b;spans.extend([length,length+len(value)-1]);parts.append(value);length+=len(value)
    if len(spans)==2:spans=spans*2
    rows.append({'text':''.join(parts),'operator':LANGUAGE_OPERATORS.index(op),'spans':spans,'group':'context_vocabulary_TRAIN','pi':pi,'fi':fi,'held_combination':(pi+fi)%3==0,'frame_id':template,'pair_id':op+'_'+str(pair)})
tmp=store/'rows.tmp';torch.save({'rows':rows,'scope':'TRAIN heldcombination split relative NEWcurriculum, historical exposure not exhaustive'},tmp);tmp.replace(store/'rows.pt');(store/'training_names_seen.json').write_text(json.dumps(sorted(seen)),encoding='utf-8')
print('rows',len(rows),'held',sum(x['held_combination'] for x in rows),flush=True)
