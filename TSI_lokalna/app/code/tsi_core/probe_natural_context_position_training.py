from pathlib import Path
import json,random,string,hashlib,torch
from system import TSISystem
from language import LANGUAGE_OPERATORS
ROOT=Path(__file__).parent;torch.set_num_threads(1);STORE=ROOT/'artifacts/natural_context_position_training';OUT=ROOT.parents[1]/'outputs/TSI_KONTEKST_NATURALNA_POZYCJA_TRENING.json'
if STORE.exists() or OUT.exists():raise RuntimeError('Existing probe, inspect before duplicate')
STORE.mkdir();rng=random.Random(649182735);blocked=set()
for path in ROOT.glob('artifacts/**/training_names_seen.json'):blocked.update(json.loads(path.read_text(encoding='utf-8')))
for path in ROOT.glob('artifacts/**/*frozen.json'):
 data=json.loads(path.read_text(encoding='utf-8'))
 if not isinstance(data,list):continue
 for r in data:
  if not isinstance(r,dict):continue
  blocked.update(r[k] for k in ['a','b','query'] if isinstance(r.get(k),str));blocked.update(r.get('arguments',[]));blocked.update(r.get('queries',[]));blocked.update(n for n,v in r.get('facts',[]))
seen=set()
def name():
 for attempt in range(10000):
  n=''.join(rng.choices(string.ascii_letters+string.digits,k=8))
  if n not in blocked and n not in seen:seen.add(n);return n
 raise RuntimeError('Name generator exhausted')
templates={'READ':'Podaj wartość {a}.','NOT':'Podaj negację {a}.','AND':'Oblicz {a} i {b}.','OR':'Oblicz {a} lub {b}.','XOR':'Oblicz {a} albo {b}.','IMPLIES':'Jeżeli {a}, to {b}.','EQUIV':'Podaj równoważność {a} i {b}.'}
rows=[]
for op in LANGUAGE_OPERATORS:
 for pair in range(8):
  a=name();b=a if pair<2 and op not in ['READ','NOT'] else name()
  for group,prefix,footer in [
   ('plain','',''),
   ('familyA_short','Dla tych danych: ',''),
   ('familyA_medium','Na podstawie tych zapisanych danych oraz dostępnych informacji: ',''),
   ('familyA_long','Na podstawie tych zapisanych danych oraz dostępnych informacji w tym zestawie wartości: ',''),
   ('familyB_short','W rozważanym zestawie: ',''),
   ('familyB_medium','Po uwzględnieniu wszystkich zapisów oraz zachowaniu podanych wartości: ',''),
   ('familyB_long','Po uwzględnieniu wszystkich zapisów oraz zachowaniu podanych wartości w aktualnie rozważanym zestawie: ','')]:

   template=prefix+templates[op]+footer;pieces=[];positions={};length=0
   for literal,key,_,_ in string.Formatter().parse(template):
    pieces.append(literal);length+=len(literal)
    if key is not None:
     value={'a':a,'b':b}[key];positions[key]=[length,length+len(value)-1];pieces.append(value);length+=len(value)
   text=''.join(pieces);assert len(text)<=160;spans=positions['a']+(positions['a'] if op in ['READ','NOT'] else positions['b'])
   rows.append(dict(text=text,operator=LANGUAGE_OPERATORS.index(op),spans=spans,group=group,pair_id=op+'_'+str(pair),same_arguments=a==b))
torch.save(dict(rows=rows,scope='New TRAIN diagnostic rows only, no test fixture examples'),STORE/'rows.pt');(STORE/'training_names_seen.json').write_text(json.dumps(sorted(seen)),encoding='utf-8')
source=ROOT/'artifacts/best/word_operator_control_50.pt';sha=hashlib.sha256(source.read_bytes()).hexdigest();system=TSISystem(source);parsed=system.language.interpret_batch([r['text'] for r in rows]);flags=[];groups={};changes=[]
for row,p in zip(rows,parsed):
 op=LANGUAGE_OPERATORS[row['operator']];args=[row['text'][a:b+1] for a,b in [row['spans'][:2],row['spans'][2:]]]
 if op in ['READ','NOT']:args=args[:1]
 oc=p['operator']==op;ac=p['arguments']==args;flags.append((oc,ac))
 g=groups.setdefault(row['group'],dict(n=0,operator=0,arguments=0,exact=0,lost_vs_plain=0,gained_vs_plain=0));g['n']+=1;g['operator']+=oc;g['arguments']+=ac;g['exact']+=oc and ac
base={row['pair_id']:oc and ac for row,(oc,ac) in zip(rows,flags) if row['group']=='plain'}
for i,(row,(oc,ac)) in enumerate(zip(rows,flags)):
 sc=base[row['pair_id']];now=oc and ac;groups[row['group']]['lost_vs_plain']+=sc and not now;groups[row['group']]['gained_vs_plain']+=not sc and now
 if sc and not now:changes.append(dict(index=i,operator=LANGUAGE_OPERATORS[row['operator']],group=row['group'],operator_correct=oc,arguments_correct=ac,same_arguments=row['same_arguments']))
assert hashlib.sha256(source.read_bytes()).hexdigest()==sha
report=dict(scope='Frozen-source NEW TRAIN diagnostic with natural introductory clauses, two vocabulary families of different lengths. Length and added words are not fully independent; no pure causal or final-readiness claim. No inference rule or model update.',seed=649182735,names_disjoint=True,source_sha=sha,groups=groups,losses=changes)
OUT.write_text(json.dumps(report,ensure_ascii=False,indent=2),encoding='utf-8');print(json.dumps(groups),flush=True)
