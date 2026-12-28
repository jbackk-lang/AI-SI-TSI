from pathlib import Path
import torch,json,random,string,hashlib
ROOT=Path(__file__).parent;STORE=ROOT/'artifacts/composition_contract_v2_corrected';OUT=ROOT.parents[1]/'outputs/TSI_KOMPOZYCJA_KONTRAKT_V2_NAZWY.json'
if OUT.exists():raise RuntimeError('Completed audit inspect before duplication')
r=random.Random(918372645);blocked=set();counts={'checkpoints':0,'failed':[]}
def collect(x):
 if isinstance(x,(list,tuple)):
  for v in x:collect(v)
 elif isinstance(x,dict):
  if isinstance(x.get('text'),str) and len(x.get('spans',[]))==4:
   for j in [0,2]:blocked.add(x['text'][x['spans'][j]:x['spans'][j+1]+1])
  for key in ['a','b','query','name']:
   if isinstance(x.get(key),str):blocked.add(x[key])
  for key in ['arguments','args','queries']:
   v=x.get(key,[])
   if isinstance(v,(list,tuple)):
    blocked.update(n for n in v if isinstance(n,str))
   elif isinstance(v,str):blocked.add(v)
  facts=x.get('facts',[])
  if isinstance(facts,dict):blocked.update(n for n in facts if isinstance(n,str))
  elif isinstance(facts,(list,tuple)):
   for fact in facts:
    if isinstance(fact,(list,tuple)) and fact and isinstance(fact[0],str):blocked.add(fact[0])
    elif isinstance(fact,dict):collect(fact)
  for v in x.values():
   if isinstance(v,(list,tuple,dict)):collect(v)
for path in ROOT.glob('artifacts/**/training_names_seen.json'):
 data=json.loads(path.read_text(encoding='utf-8-sig'))
 if isinstance(data,list):blocked.update(v for v in data if isinstance(v,str))
 else:collect(data)
for path in ROOT.glob('artifacts/**/*frozen.json'):collect(json.loads(path.read_text(encoding='utf-8-sig')))
collect(torch.load(ROOT/'artifacts/word_language_stabilization/frozen_pool.pt',weights_only=True))
for path in ROOT.glob('artifacts/**/step_*.pt'):
 try:
  cp=torch.load(path,weights_only=True,map_location='cpu');collect(cp.get('last_batch',[]));counts['checkpoints']+=1
 except Exception as exc:counts['failed'].append({'path':str(path),'error':type(exc).__name__})
 if counts['checkpoints']%2000==0:print(json.dumps({'scanned':counts['checkpoints'],'names':len(blocked)}),flush=True)
assert not counts['failed'],'Incomplete checkpoint names audit'
partitions=json.loads((STORE/'partitions.json').read_text(encoding='utf-8'));cells={}
for item in partitions['train']:cells.setdefault((item['prefix_index'],item['footer_index']),[]).append(item)
seen=set();abc=string.ascii_letters+string.digits
# Shared pairs across all7operators remove operator-specific fullname shortcut in TRAIN.
def fresh():
 for _ in range(10000):
  n=''.join(r.choices(abc,k=r.choice([3,4,8,12])))
  if n not in blocked and n not in seen:seen.add(n);return n
 raise RuntimeError('Names exhausted')
def row(item,a,b):
 text='';pos={}
 for literal,key,_,_ in string.Formatter().parse(item['template']):
  text+=literal
  if key:
   value={'a':a,'b':b}[key];pos[key]=[len(text),len(text)+len(value)-1];text+=value
 return dict(text=text,operator=item['operator'],spans=pos['a']+(pos['a'] if item['operator'] in [0,6] else pos['b']))
rows=[];pairs=[]
for key,items in cells.items():
 assert {x['operator'] for x in items}==set(range(7))
 for repeat in range(8):
  a=fresh();b=a if repeat==0 else fresh();pairs.append(dict(a=a,b=b,operators=list(range(7)),cell=key))
  for item in items:rows.append(row(item,a,b))
assert len(rows)==1344 and not seen&blocked
# Preserve original prepared TRAIN; replace only before any V2 learning.
original=STORE/'training_rows.pt';original.rename(STORE/'training_rows_before_name_audit.pt');torch.save(dict(rows=rows,seed=918372645,pair_operator_coverage=pairs),original)
(STORE/'training_names_seen.json').write_text(json.dumps(sorted(seen)),encoding='utf-8');(STORE/'blocked_names_before_training.json').write_text(json.dumps(sorted(blocked)),encoding='utf-8')
report=dict(scope='Available saved checkpoint last_batches, frozen args/arguments/query/facts and alltracked manifests; does not prove exposure never stored anywhere.',counts=counts,blocked_names=len(blocked),fresh_train_names=len(seen),train_rows=len(rows),all_pairs_cover_all7operators=True,final_partition_sha=hashlib.sha256((STORE/'partitions.json').read_bytes()).hexdigest(),final_names_gold_not_generated=True,ready_for_single_replication=True)
OUT.write_text(json.dumps(report,indent=2),encoding='utf-8');print(json.dumps(report),flush=True)
