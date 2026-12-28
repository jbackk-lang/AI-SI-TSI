from pathlib import Path
import json,random,torch
from system import TSISystem
from language import LANGUAGE_OPERATORS
ROOT=Path(__file__).parent;torch.set_num_threads(1);r=random.Random(931827654)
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
store=ROOT/'artifacts/binary_argument_name_training';store.mkdir(exist_ok=True)
if (store/'rows.pt').exists():raise RuntimeError('Already mined')
def family_name(family,right=False):
 for attempt in range(10000):
  if family=='numbered':n='symbol'+str(r.randrange(100000,999999))
  elif family=='polish':n=r.choice(['źródło','pamięć','węzeł'])+str(r.randrange(100000,999999))
  else:n=''.join(r.choices(abc,k=12 if family=='long' or (family=='different_length' and right) else 3))
  if n not in seen and n not in blocked:seen.add(n);return n
 raise RuntimeError('Name generator exhausted')
for op in ['XOR','IMPLIES']:
 for family in ['short','long','numbered','polish','different_length']:
  for repeat in range(100):
   a=family_name(family);b=family_name(family,True)
   for form,template,actual_b in [('distinct',templates[op],b),('same',templates[op],a)]:
    parts=[];spans=[];length=0
    for literal,key,fmt,conv in string.Formatter().parse(template):
     parts.append(literal);length+=len(literal)
     if key is not None:
      value=a if key=='a' else actual_b;spans.extend([length,length+len(value)-1]);parts.append(value);length+=len(value)
    rows.append({'text':''.join(parts),'operator':LANGUAGE_OPERATORS.index(op),'spans':spans,'group':op+'_'+family+'_'+form,'family':family,'form':form,'pair_id':op+'_'+family+'_'+str(repeat)})
report={'scope':'NEW TRAIN mining known binarybody, not finalheldout; same argument allowed; no actual TEST rows/names; no modellearning','arms':{}};allcorrect=[]
for mode,path in [('source1950',ROOT/'artifacts/best/word_lexical_1950.pt'),('source2050',ROOT/'artifacts/best/word_composition_replay_2050.pt'),('diverse2100',ROOT/'artifacts/best/word_context_vocabulary_2100.pt')]:
 model=TSISystem(path).language;groups={};correct=[];examples=[]
 for start in range(0,len(rows),64):
  batch=rows[start:start+64];ps=model.interpret_batch([x['text'] for x in batch])
  for row,p in zip(batch,ps):
   op=LANGUAGE_OPERATORS[row['operator']];args=[row['text'][row['spans'][h]:row['spans'][h+1]+1] for h in [0,2]];o=p['operator']==op;a=p['arguments']==args;c=o and a;correct.append(c);g=groups.setdefault(row['group'],{'n':0,'operator':0,'arguments':0,'exact':0,'wrong_duplicate':0});g['n']+=1;g['operator']+=int(o);g['arguments']+=int(a);g['exact']+=int(c);g['wrong_duplicate']+=int(not a and row['form']=='distinct' and len(p['arguments'])==2 and p['arguments'][0]==p['arguments'][1])
   if not c and len(examples)<24:examples.append({'TRAINrow':row,'prediction':p})
 report['arms'][mode]={'groups':groups,'error_examples':examples};allcorrect.append(correct);print(mode,sum(correct),len(rows),flush=True)
report['lost_vs1950']=sum(a and not b for a,b in zip(allcorrect[0],allcorrect[2]));report['gained_vs1950']=sum(not a and b for a,b in zip(allcorrect[0],allcorrect[2]));report['lost_vs2050']=sum(a and not b for a,b in zip(allcorrect[1],allcorrect[2]));tmp=store/'rows.tmp';torch.save({'rows':rows,'correct_masks':[torch.tensor(x) for x in allcorrect],'scope':report['scope']},tmp);tmp.replace(store/'rows.pt');(store/'training_names_seen.json').write_text(json.dumps(sorted(seen),ensure_ascii=False),encoding='utf-8');(ROOT.parents[1]/'outputs/TSI_XOR_IMPLIKACJA_NAZWY_TRENING.json').write_text(json.dumps(report,ensure_ascii=False,indent=2),encoding='utf-8');print({k:v for k,v in report.items() if k not in ['arms']},flush=True)
