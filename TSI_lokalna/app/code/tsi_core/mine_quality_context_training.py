from pathlib import Path
import json,random,torch
from system import TSISystem
from language import LANGUAGE_OPERATORS
ROOT=Path(__file__).parent;torch.set_num_threads(1);r=random.Random(629183754)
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
from parser_quality import ParserQuality
store=ROOT/'artifacts/parser_quality_diverse_training';store.mkdir(exist_ok=True)
if (store/'rows.pt').exists():raise RuntimeError('Mining already completed')
intros=['Proszę teraz obliczyć ','Wykonaj ocenę ','Dla aktualnego zestawu ustal ','Rozpatrując zapis, sprawdź ','Z uwzględnieniem informacji określ ','W bieżącym zadaniu wyznacz ']
footers=['; odpowiedź zapisz na końcu.','; podaj sam wynik.','; zachowaj pozostałe wartości.','; zakończ ocenę.','; bez dodatkowych operacji.','; przedstaw rezultat obliczenia.']
rows=[]
for op in LANGUAGE_OPERATORS:
 for intro in intros:
  for footer in footers:
   for repeat in range(4):
    a=fresh();b=fresh();template=intro+bodies[op]+footer;parts=[];spans=[];length=0
    for literal,key,fmt,conv in string.Formatter().parse(template):
     parts.append(literal);length+=len(literal)
     if key is not None:
      value=a if key=='a' else b;spans.extend([length,length+len(value)-1]);parts.append(value);length+=len(value)
    if len(spans)==2:spans=spans*2
    rows.append({'text':''.join(parts),'operator':LANGUAGE_OPERATORS.index(op),'spans':spans,'group':'new_quality_training_context','frame_id':intro+bodies[op]+footer})
model=ParserQuality.from_checkpoint(ROOT/'artifacts/parser_quality/context/calibrated.pt');features=[];labels=[];kinds={'operator_only':0,'arguments_only':0,'both':0}
for start in range(0,len(rows),64):
 batch=rows[start:start+64];x,(o,p,t)=model.features([z['text'] for z in batch]);features.append(x)
 for j,row in enumerate(batch):
  count=1 if row['operator'] in [0,6] else 2;expected=[row['text'][row['spans'][h]:row['spans'][h+1]+1] for h in [0,2]][:count];actual=[t[j][int(i)][0] for i in p[j].argmax(-1)[:count]];oc=int(o[j].argmax())==row['operator'];ac=actual==expected;labels.append(int(oc and ac))
  if not(oc and ac):kinds['both' if not oc and not ac else 'operator_only' if not oc else 'arguments_only']+=1
payload={'rows':rows,'features':torch.cat(features),'labels':torch.tensor(labels),'scope':'NEW TRAINING examples; not heldout and no TEST labels; parser unchanged'}
tmp=store/'rows.tmp';torch.save(payload,tmp);tmp.replace(store/'rows.pt');(store/'training_names_seen.json').write_text(json.dumps(sorted(seen)),encoding='utf-8')
report={'rows':len(rows),'correct':sum(labels),'wrong':len(rows)-sum(labels),'error_types':kinds,'names_disjoint_from_seen_and_test':not bool(seen&blocked),'model_training_performed':False,'scope':payload['scope']}
(ROOT.parents[1]/'outputs/TSI_OCENA_JAKOSCI_NOWE_DANE.json').write_text(json.dumps(report,indent=2),encoding='utf-8');print(report,flush=True)
