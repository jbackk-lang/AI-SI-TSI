from pathlib import Path
import json,random,string,re,torch,collections
from language import LANGUAGE_OPERATORS
from language_selector import LanguageSelector
ROOT=Path(__file__).parent;STORE=ROOT/'artifacts/projected_selector_short_mining';OUT=ROOT.parents[1]/'outputs/TSI_SELEKTOR_KROTKIE_NOWE_TRENING.json'
if STORE.exists() or OUT.exists():raise RuntimeError('Existing mining; inspect before duplicate')
STORE.mkdir();torch.set_num_threads(1);rng=random.Random(638291745);blocked=set();frames=set()
def shape(text,names):
 for name in sorted(set(names),key=len,reverse=True):
  if name:text=re.sub(r'(?<!\w)'+re.escape(name)+r'(?!\w)','<NAME>',text)
 return text
for path in ROOT.glob('artifacts/**/training_names_seen.json'):blocked.update(json.loads(path.read_text(encoding='utf-8')))
for path in ROOT.glob('artifacts/**/*frozen.json'):
 data=json.loads(path.read_text(encoding='utf-8'))
 if not isinstance(data,list):continue
 for r in data:
  if not isinstance(r,dict):continue
  names=[r[k] for k in ['a','b','query'] if isinstance(r.get(k),str)]+r.get('arguments',[])+r.get('queries',[])+[n for n,v in r.get('facts',[])]
  blocked.update(names)
  text=r.get('instruction',r.get('text',''))
  if text and names:frames.add(shape(text,names))
seen=set();abc=string.ascii_letters+string.digits
def fresh(family,right=False):
 for _ in range(10000):
  if family==2:n='symbol'+str(rng.randrange(100000,999999))
  elif family==3:n=rng.choice(['źródło','pamięć','węzeł'])+str(rng.randrange(10000,99999))
  else:n=''.join(rng.choices(abc,k=12 if family==1 or (family==4 and right) else 3))
  if n not in seen and n not in blocked:seen.add(n);return n
 raise RuntimeError('Bounded name generator exhausted')
templates={'OR':'Oblicz {a} lub {b}.','XOR':'Oblicz {a} albo {b}.'}
prefixes=['Dla bieżących danych: ','Według tego zapisu: ','W obecnym zestawie: ','Zgodnie z tymi danymi: ','Na podstawie tych wartości: ','Dla zapisanych informacji: ','W odniesieniu do tych danych: ','Dla rozważanych faktów: ']
rows=[];accepted={}
for op,body in templates.items():
 valid=[p for p in prefixes if shape((p+body).format(a='NAME_A',b='NAME_B'),['NAME_A','NAME_B']) not in frames][:4];assert len(valid)==4;accepted[op]=valid
 for family in range(5):
  for pair in range(24):
   a=fresh(family);b=a if pair<4 else fresh(family,True)
   for prefix in valid:
    template=prefix+body;pieces=[];positions={};length=0
    for literal,key,_,_ in string.Formatter().parse(template):
     pieces.append(literal);length+=len(literal)
     if key is not None:
      value={'a':a,'b':b}[key];positions[key]=[length,length+len(value)-1];pieces.append(value);length+=len(value)
    text=''.join(pieces);assert len(text)<=160 and shape(text,[a,b]) not in frames
    rows.append(dict(text=text,operator=LANGUAGE_OPERATORS.index(op),spans=positions['a']+positions['b'],group='family'+str(family),pair_id=op+'_'+str(family)+'_'+str(pair),frame=prefix))
torch.save(dict(rows=rows,scope='New TRAIN mining only, fullnames and normalized wholeframes excluded prior frozen fixtures'),STORE/'rows.pt');(STORE/'training_names_seen.json').write_text(json.dumps(sorted(seen)),encoding='utf-8')
paths=[ROOT/'artifacts/best/word_operator_control_50.pt',ROOT/'artifacts/context_gradient_projection/projected/step_20.pt'];model=LanguageSelector(paths);features=[];correct=[];transitions=collections.Counter();counts=collections.Counter()
for begin in range(0,len(rows),64):
 batch=rows[begin:begin+64];x,outputs=model.features([r['text'] for r in batch]);features.append(x);flags=[];ops=[]
 for o,p,t in outputs:
  current=[]
  for j,r in enumerate(batch):
   expected=[r['text'][a:b+1] for a,b in [r['spans'][:2],r['spans'][2:]]];actual=[t[j][i][0] for i in p[j].argmax(-1).tolist()]
   current.append(int(o[j].argmax())==r['operator'] and actual==expected)
  flags.append(current);ops.append(o.argmax(-1).tolist())
 for j,r in enumerate(batch):
  pair=(flags[0][j],flags[1][j]);correct.append(pair);key='both_correct' if all(pair) else 'both_wrong' if not any(pair) else 'old_only' if pair[0] else 'new_only';counts[key]+=1
  if key=='old_only':transitions[LANGUAGE_OPERATORS[r['operator']]+'->'+LANGUAGE_OPERATORS[ops[1][j]]]+=1
torch.save(dict(features=torch.cat(features),correct=torch.tensor(correct),rows=rows,expert_paths=list(map(str,paths))),STORE/'features.pt')
OUT.write_text(json.dumps(dict(scope='TRAIN mining only, no gate/experts trained. Exclusive correctness labels from training Formatter operator/args; no inference wordrule.',seed=638291745,n=len(rows),frames=accepted,names_and_wholeframes_disjoint=True,counts=dict(counts),old_only_transitions=dict(transitions)),ensure_ascii=False,indent=2),encoding='utf-8');print(json.dumps(dict(n=len(rows),counts=dict(counts),transitions=dict(transitions))),flush=True)
