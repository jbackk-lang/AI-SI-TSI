from pathlib import Path
import json,random,torch
from system import TSISystem
from language import LANGUAGE_OPERATORS
ROOT=Path(__file__).parent;torch.set_num_threads(1);r=random.Random(391827654)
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
store=ROOT/'artifacts/footer_contrast_training';store.mkdir(exist_ok=True)
if (store/'rows.pt').exists():raise RuntimeError('Already completed; inspect before rerun')
footers={'plain':'','neutral':' Zapisz sam rezultat.','calculation':' Przedstaw rezultat wykonanych obliczeń.','checking':' Przedstaw rezultat przeprowadzonego sprawdzenia.','evaluation':' Przedstaw rezultat wykonanej oceny.'}
for op in LANGUAGE_OPERATORS:
 for repeat in range(24):
  a=fresh();b=fresh();pair=op+'_'+str(repeat)
  for group,footer in footers.items():
   template=templates[op][:-1]+'.'+footer;parts=[];spans=[];length=0
   for literal,key,fmt,conv in string.Formatter().parse(template):
    parts.append(literal);length+=len(literal)
    if key is not None:
     value=a if key=='a' else b;spans.extend([length,length+len(value)-1]);parts.append(value);length+=len(value)
   if len(spans)==2:spans=spans*2
   rows.append({'text':''.join(parts),'operator':LANGUAGE_OPERATORS.index(op),'spans':spans,'group':group,'pair_id':pair})
system=TSISystem(ROOT/'artifacts/best/word_lexical_1950.pt');parsed=[]
for start in range(0,len(rows),64):parsed.extend(system.language.interpret_batch([z['text'] for z in rows[start:start+64]]))
results={};baselines={};details=[]
for row,p in zip(rows,parsed):
 op=LANGUAGE_OPERATORS[row['operator']];count=1 if op in ['READ','NOT'] else 2;args=[row['text'][row['spans'][h]:row['spans'][h+1]+1] for h in [0,2]][:count];o=p['operator']==op;a=p['arguments']==args;good=o and a
 if row['group']=='plain':baselines[row['pair_id']]=(p,good)
 bp,bgood=baselines[row['pair_id']];g=results.setdefault(row['group'],{'n':0,'operator':0,'arguments':0,'exact':0,'lost_vs_plain':0,'gained_vs_plain':0,'operator_changed':0,'arguments_changed':0});g['n']+=1;g['operator']+=int(o);g['arguments']+=int(a);g['exact']+=int(good);g['lost_vs_plain']+=int(bgood and not good);g['gained_vs_plain']+=int(not bgood and good);g['operator_changed']+=int(p['operator']!=bp['operator']);g['arguments_changed']+=int(p['arguments']!=bp['arguments'])
 if bgood and not good:details.append({'row':row,'predicted':p,'plain':bp})
tmp=store/'rows.tmp';torch.save({'rows':rows,'scope':'NEW TRAINING paired diagnostic, not heldout'},tmp);tmp.replace(store/'rows.pt');(store/'training_names_seen.json').write_text(json.dumps(sorted(seen)),encoding='utf-8')
report={'scope':'New TRAINING only; frozen parser; identical body/names paired footers; no test rows or weights modified','rows':len(rows),'groups':results,'lost_examples':details[:20],'new_names_disjoint':not bool(seen&blocked)}
(ROOT.parents[1]/'outputs/TSI_DOPISKI_KONTRAST_TRENING_DIAGNOZA.json').write_text(json.dumps(report,ensure_ascii=False,indent=2),encoding='utf-8');print(json.dumps(results),flush=True)
