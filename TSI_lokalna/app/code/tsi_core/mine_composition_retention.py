from pathlib import Path
import json,random,torch
from system import TSISystem
from language import LANGUAGE_OPERATORS
ROOT=Path(__file__).parent;torch.set_num_threads(1);r=random.Random(827361945)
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
store=ROOT/'artifacts/composition_retention_mining';store.mkdir(exist_ok=True)
if (store/'rows.pt').exists():raise RuntimeError('Already mined')
intros=['W obecnym zadaniu proszę ustalić ','Dla aktualnego stanu ustal ','Rozpatrując te wartości, wyznacz ','Z uwzględnieniem bieżących danych, określ ','Proszę rozstrzygnąć ','W pamięci sprawdź ']
footers=[' i zapisz sam rezultat.',' oraz przedstaw odpowiedź końcową.',' bez modyfikowania danych.',' po zakończeniu podaj odpowiedź.','; podaj rezultat tej operacji.',' a potem zapisz wynik.']
for op in LANGUAGE_OPERATORS:
 for prefix in intros:
  for suffix in footers:
   for repeat in range(4):
    a=fresh();b=fresh();template=prefix+bodies[op]+suffix;parts=[];spans=[];length=0
    for literal,key,fmt,conv in string.Formatter().parse(template):
     parts.append(literal);length+=len(literal)
     if key is not None:
      value=a if key=='a' else b;spans.extend([length,length+len(value)-1]);parts.append(value);length+=len(value)
    if len(spans)==2:spans=spans*2
    rows.append({'text':''.join(parts),'operator':LANGUAGE_OPERATORS.index(op),'spans':spans,'group':'new_training_composition','frame_id':prefix+bodies[op]+suffix})
allcorrect=[];errors=[]
for name,path in [('source',ROOT/'artifacts/best/word_lexical_1950.pt'),('candidate',ROOT/'artifacts/word_footer_contrast/contrast/step_2000.pt')]:
 model=TSISystem(path).language;correct=[]
 for start in range(0,len(rows),64):
  batch=rows[start:start+64];parsed=model.interpret_batch([x['text'] for x in batch])
  for row,p in zip(batch,parsed):
   op=LANGUAGE_OPERATORS[row['operator']];count=1 if op in ['READ','NOT'] else 2;args=[row['text'][row['spans'][h]:row['spans'][h+1]+1] for h in [0,2]][:count];correct.append(p['operator']==op and p['arguments']==args)
 allcorrect.append(correct);print(name,sum(correct),len(rows),flush=True)
a,b=allcorrect;retention=[i for i,(x,y) in enumerate(zip(a,b)) if x and not y];gains=[i for i,(x,y) in enumerate(zip(a,b)) if not x and y];bothwrong=[i for i,(x,y) in enumerate(zip(a,b)) if not x and not y]
tmp=store/'rows.tmp';torch.save({'rows':rows,'source_correct':torch.tensor(a),'candidate_correct':torch.tensor(b),'retention_indices':retention,'gain_indices':gains,'both_wrong_indices':bothwrong,'scope':'NEW TRAINING ONLY not independent heldout; all labels generated not TESTgold'},tmp);tmp.replace(store/'rows.pt');(store/'training_names_seen.json').write_text(json.dumps(sorted(seen)),encoding='utf-8')
report={'rows':len(rows),'source_exact':sum(a),'candidate_exact':sum(b),'source_only_correct':len(retention),'candidate_only_correct':len(gains),'both_wrong':len(bothwrong),'retention_frames':len(set(rows[i]['frame_id'] for i in retention)),'new_full_names_disjoint':not bool(seen&blocked),'training_performed':False,'scope':'Data mining TRAIN only; not gate achieved performance/heldout','retention_examples':[rows[i] for i in retention[:12]]}
(ROOT.parents[1]/'outputs/TSI_KOMPOZYCJE_RETENCJA_NOWE_DANE.json').write_text(json.dumps(report,ensure_ascii=False,indent=2),encoding='utf-8');print({k:v for k,v in report.items() if k!='retention_examples'},flush=True)
