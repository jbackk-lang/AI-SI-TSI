from pathlib import Path
import json,random,torch
from system import TSISystem
from language import LANGUAGE_OPERATORS
ROOT=Path(__file__).parent;torch.set_num_threads(1);r=random.Random(781293654)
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
store=ROOT/'artifacts/new_context_vocabulary_training';store.mkdir(exist_ok=True)
if (store/'rows.pt').exists():raise RuntimeError('Mining already exists')
variants={
 'plain':('',''),
 'known_prefix':('Na podstawie pamięci, ustal ',''),
 'novel_prefix':('W ramach bieżącego zestawienia rozpoznaj ',''),
 'known_footer':('',' i podaj wynik.'),
 'novel_footer':('','; następnie sformułuj zwięzłą odpowiedź.'),
 'known_both':('Na podstawie pamięci, ustal ',' i podaj wynik.'),
 'novel_both':('W ramach bieżącego zestawienia rozpoznaj ','; następnie sformułuj zwięzłą odpowiedź.')}
for op in LANGUAGE_OPERATORS:
 for pair in range(12):
  a=fresh();b=fresh()
  for group,(prefix,footer) in variants.items():
   template=templates[op] if group=='plain' else prefix+bodies[op]+footer;parts=[];spans=[];length=0
   for literal,key,fmt,conv in string.Formatter().parse(template):
    parts.append(literal);length+=len(literal)
    if key is not None:
     value=a if key=='a' else b;spans.extend([length,length+len(value)-1]);parts.append(value);length+=len(value)
   if len(spans)==2:spans=spans*2
   rows.append({'text':''.join(parts),'operator':LANGUAGE_OPERATORS.index(op),'spans':spans,'group':group,'pair_id':op+'_'+str(pair),'frame_id':template})
report={'scope':'NEW TRAINING paired vocabulary/context changes; no TEST rows/names or weight training; novel words relative saved source coverage not universal novelty guarantee','arms':{}};allcorrect=[]
for mode,path in [('source1950',ROOT/'artifacts/best/word_lexical_1950.pt'),('candidate2050',ROOT/'artifacts/best/word_composition_replay_2050.pt')]:
 model=TSISystem(path).language;groups={};correct=[];plain={};known={};predictions=[]
 for start in range(0,len(rows),64):
  batch=rows[start:start+64];ps=model.interpret_batch([x['text'] for x in batch])
  for row,p in zip(batch,ps):
   count=1 if row['operator'] in [0,6] else 2;op=LANGUAGE_OPERATORS[row['operator']];args=[row['text'][row['spans'][h]:row['spans'][h+1]+1] for h in [0,2]][:count];o=p['operator']==op;a=p['arguments']==args;c=o and a;correct.append(c);predictions.append(p)
   if row['group']=='plain':plain[row['pair_id']]=c
   g=groups.setdefault(row['group'],{'n':0,'operator':0,'arguments':0,'exact':0,'lost_vs_plain':0,'wrong_duplicate':0,'context_argument':0});g['n']+=1;g['operator']+=int(o);g['arguments']+=int(a);g['exact']+=int(c);g['lost_vs_plain']+=int(plain[row['pair_id']] and not c);g['wrong_duplicate']+=int(not a and len(p['arguments'])==2 and p['arguments'][0]==p['arguments'][1]);g['context_argument']+=int(not a and any(x not in args for x in p['arguments']))
 report['arms'][mode]=groups;allcorrect.append(correct);print(mode,groups,flush=True)
a,b=allcorrect;report['source_only_correct']=sum(x and not y for x,y in zip(a,b));report['candidate_only_correct']=sum(not x and y for x,y in zip(a,b));report['both_wrong']=sum(not x and not y for x,y in zip(a,b));tmp=store/'rows.tmp';torch.save({'rows':rows,'source_correct':torch.tensor(a),'candidate_correct':torch.tensor(b),'scope':report['scope']},tmp);tmp.replace(store/'rows.pt');(store/'training_names_seen.json').write_text(json.dumps(sorted(seen)),encoding='utf-8');(ROOT.parents[1]/'outputs/TSI_NOWY_KONTEKST_SLOWNIK_TRENING.json').write_text(json.dumps(report,indent=2,ensure_ascii=False),encoding='utf-8');print('source-only',report['source_only_correct'],'candidate-only',report['candidate_only_correct'],'bothwrong',report['both_wrong'],flush=True)
