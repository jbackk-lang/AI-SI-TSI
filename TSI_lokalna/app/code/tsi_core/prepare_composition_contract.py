from pathlib import Path
import torch,json,random,string,hashlib,re
ROOT=Path(__file__).parent;STORE=ROOT/'artifacts/composition_contract';OUT=ROOT.parents[1]/'outputs/TSI_KOMPOZYCJA_KONTRAKT_DANE.json'
if STORE.exists() or OUT.exists():raise RuntimeError('Existing preparation inspect before duplication')
STORE.mkdir();r=random.Random(831729465);blocked=set();historic=set();counts={'read_checkpoints':0,'rows':0,'unreadable':[]}
def names(row):return [row['text'][a:b+1] for a,b in [row['spans'][:2],row['spans'][2:]]]
def frame(row):
 text=row['text'];spans=sorted(set(tuple(row['spans'][i:i+2]) for i in [0,2]),reverse=True)
 for a,b in spans:text=text[:a]+' {name} '+text[b+1:]
 return re.sub(r'\s+',' ',text.casefold()).strip()
def add(row):
 if isinstance(row,dict) and isinstance(row.get('text'),str) and len(row.get('spans',[]))==4:
  historic.add(frame(row));blocked.update(names(row));counts['rows']+=1
pool=torch.load(ROOT/'artifacts/word_language_stabilization/frozen_pool.pt',weights_only=True)['batches']
for batch in pool:
 for row in batch:add(row)
# Audit saved last batches in available checkpoint lineage, not just latest small replay.
for path in ROOT.glob('artifacts/**/step_*.pt'):
 try:
  data=torch.load(path,weights_only=True,map_location='cpu');counts['read_checkpoints']+=1
  for row in data.get('last_batch',[]):add(row)
 except Exception as exc:counts['unreadable'].append({'path':str(path),'error':type(exc).__name__})
for path in ROOT.glob('artifacts/**/training_names_seen.json'):blocked.update(json.loads(path.read_text(encoding='utf-8-sig')))
def collect(x):
 if isinstance(x,list):
  for v in x:collect(v)
 elif isinstance(x,dict):
  for key in ['a','b','query']:
   if isinstance(x.get(key),str):blocked.add(x[key])
  for key in ['arguments','queries']:blocked.update(v for v in x.get(key,[]) if isinstance(v,str))
  for fact in x.get('facts',[]):
   if isinstance(fact,(tuple,list)) and fact:blocked.add(fact[0])
  for v in x.values():
   if isinstance(v,(dict,list)):collect(v)
for path in ROOT.glob('artifacts/**/*frozen.json'):collect(json.loads(path.read_text(encoding='utf-8-sig')))
prefix=['Wykonaj ocenę zapisu: ','W oparciu o dane rozwiąż: ','Rozważ następujące wyrażenie: ','Dla opisanej sytuacji policz: ','Zadanie do wykonania brzmi: ','Przedstaw wartość działania: ']
footer=[' Wynik dołącz do odpowiedzi.',' Zakończ podaniem wartości.',' Otrzymany rezultat zapisz.',' Następnie wyświetl odpowiedź.',' Po wykonaniu przedstaw wartość.',' Odpowiedź podaj na końcu.']
bodies=['nie {a}','{a} i {b}','{a} lub {b}','{a} albo {b}','jeżeli {a}, to {b}','{a} wtedy i tylko wtedy gdy {b}','wartość {a}']
lexprefix=['Dokonaj ewaluacji zapisu: ','Przeanalizuj niniejszą operację: '];lexfooter=[' Zaprezentuj konkluzję rachunku.',' Zaraportuj uzyskany rezultat.']
def row(op,a,b,template):
 text='';pos={}
 for literal,key,_,_ in string.Formatter().parse(template):
  text+=literal
  if key:
   value={'a':a,'b':b}[key];pos[key]=[len(text),len(text)+len(value)-1];text+=value
 return dict(text=text,operator=op,spans=pos['a']+(pos['a'] if op in [0,6] else pos['b']))
partitions={'train':[],'development_whole_combinations':[],'final_whole_combinations':[],'final_new_lexicon':[]};normalized={k:set() for k in partitions}
for i,p in enumerate(prefix):
 for j,f in enumerate(footer):
  split='final_whole_combinations' if (i*6+j)%6==0 else 'development_whole_combinations' if (i*6+j)%6==1 else 'train'
  for op,body in enumerate(bodies):
   template=p+body+f;key=frame(row(op,'NAMELEFT','NAMERIGHT',template))
   if key in historic:continue
   partitions[split].append(dict(operator=op,template=template));normalized[split].add(key)
for p in lexprefix:
 for f in lexfooter:
  for op,body in enumerate(bodies):
   template=p+body+f;key=frame(row(op,'NAMELEFT','NAMERIGHT',template))
   if key not in historic:partitions['final_new_lexicon'].append(dict(operator=op,template=template));normalized['final_new_lexicon'].add(key)
for a in partitions:
 assert partitions[a]
 for b in partitions:
  if a!=b:assert not normalized[a]&normalized[b]
seen=set();alphabet=string.ascii_letters+string.digits
def fresh():
 for _ in range(10000):
  n=''.join(r.choices(alphabet,k=r.choice([3,4,8,12])))
  if n not in blocked and n not in seen:seen.add(n);return n
 raise RuntimeError('Names exhausted')
training=[]
for item in partitions['train']:
 for repeat in range(8):
  a=fresh();b=a if repeat==0 else fresh();training.append(row(item['operator'],a,b,item['template']))
assert not seen&blocked
# Final partitions store templates only: no final names/facts/gold generated or revealed before learning.
torch.save(dict(rows=training,seed=831729465),STORE/'training_rows.pt');(STORE/'training_names_seen.json').write_text(json.dumps(sorted(seen)),encoding='utf-8');(STORE/'partitions.json').write_text(json.dumps(partitions,ensure_ascii=False,indent=2),encoding='utf-8');(STORE/'historical_frames.json').write_text(json.dumps(sorted(historic),ensure_ascii=False),encoding='utf-8')
report=dict(scope='Prelearning wholeframe partition audit of available historicalpool and saved step last_batches; no claim exhaustive exposure beyond available checkpoints. Final names/gold notgenerated.',counts=counts,unique_historical_frames=len(historic),partition_templates={k:len(v) for k,v in partitions.items()},train_rows=len(training),name_disjoint=True,normalized_partition_disjoint=True,historical_frame_overlap=0,final_new_lexicon_limitation='new wrapper list distinct from training wrappers; historical individual-word exposure notclaimed absent',ready_for_training=not counts['unreadable'])
OUT.write_text(json.dumps(report,ensure_ascii=False,indent=2),encoding='utf-8');print(json.dumps({k:v for k,v in report.items() if k!='counts'}),flush=True)
