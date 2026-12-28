from pathlib import Path
import json,random,torch
from system import TSISystem
from language import LANGUAGE_OPERATORS
ROOT=Path(__file__).parent;torch.set_num_threads(1);r=random.Random(519283746)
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
store=ROOT/'artifacts/name_family_composition_training';store.mkdir(exist_ok=True)
if (store/'rows.pt').exists():raise RuntimeError('Already mined')
def family_name(family,right=False):
 for attempt in range(10000):
  if family=='numbered':n='symbol'+str(r.randrange(100000,999999))
  elif family=='polish':n=r.choice(['źródło','pamięć','węzeł'])+str(r.randrange(100000,999999))
  else:n=''.join(r.choices(abc,k=12 if family=='long' or (family=='different_length' and right) else 3))
  if n not in seen and n not in blocked:seen.add(n);return n
 raise RuntimeError('Name space exhausted')
for op in LANGUAGE_OPERATORS:
 for family in ['short','long','numbered','polish','different_length']:
  for repeat in range(8):
   a=family_name(family);b=family_name(family,True)
   for form,template in [('plain',templates[op]),('context','Przy takim zapisie ustal '+bodies[op]+' i przedstaw odpowiedź.'),('footer',templates[op]+' Zakończ zapisaniem rezultatu oceny.')]:
    parts=[];spans=[];length=0
    for literal,key,fmt,conv in string.Formatter().parse(template):
     parts.append(literal);length+=len(literal)
     if key is not None:
      value=a if key=='a' else b;spans.extend([length,length+len(value)-1]);parts.append(value);length+=len(value)
    if len(spans)==2:spans=spans*2
    rows.append({'text':''.join(parts),'operator':LANGUAGE_OPERATORS.index(op),'spans':spans,'group':family+'_'+form,'family':family,'form':form,'frame_id':template})
report={'scope':'NEW TRAINING data-only five name families x3forms; labels generator only, no TEST gold/weights; plain knownbody intentionally reused','arms':{}};allcorrect=[]
for mode,path in [('source1950',ROOT/'artifacts/best/word_lexical_1950.pt'),('candidate2050',ROOT/'artifacts/best/word_composition_replay_2050.pt')]:
 model=TSISystem(path).language;groups={};correct=[]
 for start in range(0,len(rows),64):
  batch=rows[start:start+64];ps=model.interpret_batch([x['text'] for x in batch])
  for row,p in zip(batch,ps):
   op=LANGUAGE_OPERATORS[row['operator']];count=1 if op in ['READ','NOT'] else 2;args=[row['text'][row['spans'][h]:row['spans'][h+1]+1] for h in [0,2]][:count];o=p['operator']==op;a=p['arguments']==args;c=o and a;correct.append(c);g=groups.setdefault(row['group'],{'n':0,'operator':0,'arguments':0,'exact':0,'wrong_duplicate':0,'wrong_context_argument':0});g['n']+=1;g['operator']+=int(o);g['arguments']+=int(a);g['exact']+=int(c);g['wrong_duplicate']+=int(not a and len(p['arguments'])==2 and p['arguments'][0]==p['arguments'][1]);g['wrong_context_argument']+=int(not a and any(v not in args for v in p['arguments']))
 report['arms'][mode]=groups;allcorrect.append(correct);print(mode,sum(correct),len(rows),flush=True)
a,b=allcorrect;byfamily={}
for family in ['short','long','numbered','polish','different_length']:
 ids=[i for i,row in enumerate(rows) if row['family']==family];byfamily[family]={'n':len(ids),'source_correct':sum(a[i] for i in ids),'candidate_correct':sum(b[i] for i in ids),'source_only_correct':sum(a[i] and not b[i] for i in ids),'candidate_only_correct':sum(not a[i] and b[i] for i in ids),'both_wrong':sum(not a[i] and not b[i] for i in ids)}
report['families']=byfamily;report['names_disjoint']=not bool(seen&blocked);tmp=store/'rows.tmp';torch.save({'rows':rows,'source_correct':torch.tensor(a),'candidate_correct':torch.tensor(b),'scope':report['scope']},tmp);tmp.replace(store/'rows.pt');(store/'training_names_seen.json').write_text(json.dumps(sorted(seen),ensure_ascii=False),encoding='utf-8');(ROOT.parents[1]/'outputs/TSI_RODZINY_NAZW_KOMPOZYCJE_TRENING.json').write_text(json.dumps(report,ensure_ascii=False,indent=2),encoding='utf-8');print(byfamily,flush=True)
