from pathlib import Path
import json,torch,random,string
from language_selector import LanguageSelector
from language import LANGUAGE_OPERATORS
ROOT=Path(__file__).parent;torch.set_num_threads(1);r=random.Random(719283645)
model=LanguageSelector.from_checkpoint(ROOT/'artifacts/lexical_selector/step_100.pt');blocked=set()
for path in ROOT.glob('artifacts/**/*frozen.json'):
 data=json.loads(path.read_text(encoding='utf-8'))
 if not isinstance(data,list):continue
 for x in data:
  if not isinstance(x,dict):continue
  blocked.update(x[k] for k in ['a','b','query'] if isinstance(x.get(k),str));blocked.update(x.get('arguments',[]));blocked.update(x.get('queries',[]));blocked.update(n for n,v in x.get('facts',[]))
store=ROOT/'artifacts/lexical_selector_mining';store.mkdir(exist_ok=True)
if (store/'rows.pt').exists():raise RuntimeError('Already mined; inspect before rerun')
def name():
 for _ in range(10000):
  w=''.join(r.choices(string.ascii_letters+string.digits,k=r.choice([3,4,5])))
  if w not in blocked:return w
 raise RuntimeError('Exhausted names')
forms={'READ':['Podaj wartość {a}.','Na podstawie pamięci, proszę rozstrzygnij wartość {a} i podaj wynik.'],'NOT':['Podaj negację {a}.','Na podstawie pamięci, proszę rozstrzygnij negację {a} i podaj wynik.'],'AND':['Oblicz {a} i {b}.','Na podstawie pamięci, proszę rozstrzygnij {a} oraz {b} i podaj wynik.'],'OR':['Oblicz {a} lub {b}.','Na podstawie pamięci, proszę rozstrzygnij {a} lub {b} i podaj wynik.'],'XOR':['Oblicz {a} albo {b}.','Na podstawie pamięci, proszę rozstrzygnij {a} albo {b} i podaj wynik.'],'IMPLIES':['Jeżeli {a}, to {b}.','Na podstawie pamięci, proszę rozstrzygnij jeśli {a}, to {b} i podaj wynik.'],'EQUIV':['Podaj równoważność {a} i {b}.','Na podstawie pamięci, proszę rozstrzygnij równoważność {a} i {b} i podaj wynik.']}
rows=[];seen=set()
for pair in range(128):
 a=name();b=name()
 while a==b:b=name()
 seen.update([a,b])
 for op in LANGUAGE_OPERATORS:
  for template in forms[op]:
   parts=[];positions={};length=0
   for literal,key,fmt,conversion in string.Formatter().parse(template):
    parts.append(literal);length+=len(literal)
    if key is not None:
     value={'a':a,'b':b}[key];positions[key]=[length,length+len(value)-1];parts.append(value);length+=len(value)
   rows.append({'text':''.join(parts),'operator':LANGUAGE_OPERATORS.index(op),'spans':positions['a']+(positions['a'] if op in ['READ','NOT'] else positions['b']),'group':'new_training_disagreement_mining'})
features=[];targets=[];usable=[];counts=[0,0];duplicates=[0,0]
for start in range(0,len(rows),64):
 batch=rows[start:start+64];x,outputs=model.features([a['text'] for a in batch]);features.append(x);flags=[];dups=[]
 for o,p,t in outputs:
  f=[];dup=[]
  for j,row in enumerate(batch):
   count=1 if row['operator'] in [0,6] else 2;expected=[row['text'][row['spans'][h]:row['spans'][h+1]+1] for h in [0,2]][:count];actual=[t[j][int(k)][0] for k in p[j].argmax(-1)[:count]]
   f.append(int(o[j].argmax())==row['operator'] and actual==expected);dup.append(count==2 and actual[0]==actual[1])
  flags.append(torch.tensor(f));dups.append(dup)
 mask=flags[0]^flags[1];labels=(~flags[0]&flags[1]).long();targets.append(labels);usable.append(mask)
 for j in range(len(batch)):
  if mask[j]:k=int(labels[j]);counts[k]+=1;duplicates[k]+=dups[1-k][j]
torch.save({'rows':rows},store/'rows.pt');torch.save({'features':torch.cat(features),'targets':torch.cat(targets),'usable':torch.cat(usable)},store/'features.pt');(store/'training_names_seen.json').write_text(json.dumps(sorted(seen)),encoding='utf-8')
report={'scope':'New TRAINING examples, test fullnames excluded; labels operator/required args from generator only; no test answers','rows':len(rows),'exclusive_correct_counts':counts,'wrong_expert_duplicate_counts':duplicates}
(ROOT.parents[1]/'outputs/TSI_SELEKTOR_NOWE_PRZYKLADY_TRENING.json').write_text(json.dumps(report,indent=2),encoding='utf-8');print(report,flush=True)
