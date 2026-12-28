from pathlib import Path
import json,random,torch
from system import TSISystem
from language import LANGUAGE_OPERATORS
ROOT=Path(__file__).parent;torch.set_num_threads(1);r=random.Random(519283764)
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
store=ROOT/'artifacts/context_components_clean_training';store.mkdir(exist_ok=True)
if (store/'rows.pt').exists():raise RuntimeError('Dataset exists')
prefixes=['Dla aktualnego zapisu: ','W odniesieniu do dostępnych informacji: ','Korzystając z bieżącego zestawu wartości: ']
footers=['; na koniec zapisz rezultat rozumowania.','; odpowiedź przedstaw po zakończeniu oceny.','; zapisz wynik bez dodatkowego komentarza.']
for op in LANGUAGE_OPERATORS:
 for pair in range(12):
  a=fresh();b=fresh();template=templates[op]
  for group,prefix,footer in [('plain','','')]+[('prefix_'+str(i),p,'') for i,p in enumerate(prefixes)]+[('footer_'+str(j),'',f) for j,f in enumerate(footers)]+[('both_'+str(i)+'_'+str(j),p,f) for i,p in enumerate(prefixes) for j,f in enumerate(footers)]:
   # Exact SAME complete operator body in all variants; no nominalbody/form confound.
   frame=prefix+template+footer;parts=[];spans=[];length=0
   for literal,key,fmt,conv in string.Formatter().parse(frame):
    parts.append(literal);length+=len(literal)
    if key is not None:
     value=a if key=='a' else b;spans.extend([length,length+len(value)-1]);parts.append(value);length+=len(value)
   if len(spans)==2:spans=spans*2
   rows.append({'text':''.join(parts),'operator':LANGUAGE_OPERATORS.index(op),'spans':spans,'group':group,'pair_id':op+'_'+str(pair),'frame_id':frame})
model=TSISystem(ROOT/'artifacts/best/word_operator_control_50.pt').language;groups={};truth={};correct=[];examples=[]
for start in range(0,len(rows),64):
 batch=rows[start:start+64];ps=model.interpret_batch([x['text'] for x in batch])
 for row,p in zip(batch,ps):
  op=LANGUAGE_OPERATORS[row['operator']];count=1 if op in ['READ','NOT'] else 2;args=[row['text'][row['spans'][h]:row['spans'][h+1]+1] for h in [0,2]][:count];o=p['operator']==op;a=p['arguments']==args;c=o and a;correct.append(c);truth[(row['pair_id'],row['group'])]=c;g=groups.setdefault(row['group'],{'n':0,'operator':0,'arguments':0,'exact':0,'wrong_duplicate':0,'context_argument':0});g['n']+=1;g['operator']+=int(o);g['arguments']+=int(a);g['exact']+=int(c);g['wrong_duplicate']+=int(not a and len(p['arguments'])==2 and p['arguments'][0]==p['arguments'][1]);g['context_argument']+=int(not a and any(x not in args for x in p['arguments']))
  if not c and len(examples)<24:examples.append({'TRAINrow':row,'parse':p})
interaction=0
for row,c in zip(rows,correct):
 if row['group'].startswith('both_'):
  _,i,j=row['group'].split('_');interaction+=int(truth[(row['pair_id'],'prefix_'+i)] and truth[(row['pair_id'],'footer_'+j)] and not c)
tmp=store/'rows.tmp';torch.save({'rows':rows,'correct':torch.tensor(correct),'scope':'NEWTRAIN componentdiagnostic only, no TEST gold'},tmp);tmp.replace(store/'rows.pt');(store/'training_names_seen.json').write_text(json.dumps(sorted(seen)),encoding='utf-8')
report={'scope':'NEW TRAIN grammatical context clauses with complete original imperative body/punctuation identical across components; no weights/testrowlearning; incomplete-body alternatives excluded','rows':len(rows),'groups':groups,'both_wrong_despite_components_correct':interaction,'error_examples':examples,'names_disjoint':not bool(seen&blocked)}
(ROOT.parents[1]/'outputs/TSI_KOMPOZYCJA_CZYSTE_RAMY_DIAGNOZA.json').write_text(json.dumps(report,indent=2,ensure_ascii=False),encoding='utf-8');print(groups,flush=True);print('interaction_only_errors',interaction,flush=True)
