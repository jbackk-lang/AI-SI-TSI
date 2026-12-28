from pathlib import Path
import torch,json,random,re,hashlib,os
from system import TSISystem
from word_context_expansion import WordContextExpansion
from word_language import tokenize
ROOT=Path(__file__).parent;OUT=ROOT.parents[1]/'outputs/TSI_POLSKIE_SLOWA_ANGIELSKIE_WEKTORY.json';STORE=ROOT/'artifacts/english_word_swap_experiment'
if STORE.exists() or OUT.exists():raise RuntimeError('Existing word swap inspect before duplicate')
STORE.mkdir();torch.set_num_threads(1);config=json.loads((ROOT/'active_system.json').read_text(encoding='utf-8'));checkpoint=ROOT/config['language_checkpoint'];sha=hashlib.sha256(checkpoint.read_bytes()).hexdigest();cp=torch.load(checkpoint,weights_only=True);assert cp['expansion_width']==128
# Explicit USER-requested vocabulary swap only. No operation classifier/truth/answer rules.
PL_EN={'Podaj':'Give','wartość':'value','negację':'negation','Oblicz':'Calculate','i':'and','lub':'or','albo':'xor','Jeżeli':'If','to':'then','równoważność':'equivalence','Na':'On','podstawie':'basis','pamięci':'memory','po':'after','czym':'which','podaj':'give','wynik':'result'}
assert len(set(PL_EN.values()))==len(PL_EN);EN_PL={v:k for k,v in PL_EN.items()}
class EnglishWordVectorSwap(WordContextExpansion):
 def vectors(self,words):return super().vectors([EN_PL.get(w,w) for w in words])
base=TSISystem(checkpoint);swapped=TSISystem(checkpoint);model=EnglishWordVectorSwap(swapped.reasoning.base.model,128);model.load_trainable_state(cp['weights']);model.eval();swapped.language=model
for system in [base,swapped]:
 for v in system.language.parameters():v.requires_grad_(False)
patterns={'NOT':'Podaj negację {a}.','AND':'Oblicz {a} i {b}.','OR':'Oblicz {a} lub {b}.','XOR':'Oblicz {a} albo {b}.','IMPLIES':'Jeżeli {a}, to {b}.','EQUIV':'Podaj równoważność {a} i {b}.','READ':'Podaj wartość {a}.'}
blocked=set(json.loads((ROOT/'artifacts/composition_contract_v2_corrected/blocked_names_before_training.json').read_text(encoding='utf-8')))|set(PL_EN)|set(EN_PL)
for path in ROOT.glob('artifacts/**/training_names_seen.json'):
 x=json.loads(path.read_text(encoding='utf-8-sig'))
 if isinstance(x,list):blocked.update(v for v in x if isinstance(v,str))
def collect(x):
 if isinstance(x,(tuple,list)):
  for v in x:collect(v)
 elif isinstance(x,dict):
  for key in ['a','b','query','name']:
   if isinstance(x.get(key),str):blocked.add(x[key])
  for key in ['args','arguments','queries']:blocked.update(v for v in x.get(key,[]) if isinstance(v,str))
  for f in x.get('facts',[]):
   if isinstance(f,(tuple,list)) and f:blocked.add(f[0])
  for v in x.values():
   if isinstance(v,(tuple,list,dict)):collect(v)
for path in ROOT.glob('artifacts/**/*frozen.json'):collect(json.loads(path.read_text(encoding='utf-8-sig')))
r=random.Random(873192645);seen=set();alphabet='abcdefghijklmnopqrstuvwxyzABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789'
def fresh():
 for _ in range(10000):
  n=''.join(r.choices(alphabet,k=r.choice([4,8,12])))
  if n not in blocked and n not in seen:seen.add(n);return n
 raise RuntimeError('Names exhausted')
def translate(text):
 pieces=[];offset=0
 for word,start,end in tokenize(text):pieces.extend([text[offset:start],PL_EN.get(word,word)]);offset=end
 pieces.append(text[offset:]);return ''.join(pieces)
def gold(op,a,b):
 if op=='READ':return a
 if op=='NOT':return [1,0,2][a]
 if op=='AND':return 1 if 1 in [a,b] else 2 if 2 in [a,b] else 0
 if op=='OR':return 0 if 0 in [a,b] else 2 if 2 in [a,b] else 1
 if op=='IMPLIES':return gold('OR',gold('NOT',a,b),b)
 value=2 if 2 in [a,b] else int(a==b)
 return value if op=='XOR' else [1,0,2][value]
rows=[]
for op,template in patterns.items():
 for a in range(3):
  for b in range(3):
   left=fresh();right=fresh()
   for order in range(2):
    facts=[(left,a),(right,b)];facts=facts[::-1] if order else facts
    for group,frame in [('known',template),('prefix','Na podstawie pamięci, '+template),('footer',template+' po czym podaj wynik.')]:
     text=frame.format(a=left,b=right);english=translate(text);rows.append(dict(facts=facts,polish=text,english=english,operator=op,arguments=[left] if op in ['READ','NOT'] else [left,right],gold=gold(op,a,b),group=group))
# Valid sameargument cases across allstates, not an inference rejection rule.
for op in ['AND','OR','XOR','IMPLIES','EQUIV']:
 for state in range(3):
  name=fresh();text=patterns[op].format(a=name,b=name);rows.append(dict(facts=[(name,state)],polish=text,english=translate(text),operator=op,arguments=[name,name],gold=gold(op,state,state),group='same_argument'))
(STORE/'cases_frozen.json').write_text(json.dumps(rows,ensure_ascii=False,indent=2),encoding='utf-8');(STORE/'vocabulary_swap.json').write_text(json.dumps(PL_EN,ensure_ascii=False,indent=2),encoding='utf-8')
report=dict(scope='One USER-authorized lexical vector alias experiment, no learning. Literal word swap preserves Polish token order, may not be idiomatic English. Not a nativeEnglishmodel/generaltranslator; mapping doesnot emitoperation/args/answers. Names do not coincide with vocabulary aliases in this test. Learned NN parsing and frozen NNmemorylogic compute answers; goldusedmetricsONLY.',checkpoint_sha=sha,n=len(rows),fresh_names_disjoint=True,weights_updated=False,arms={},status='running')
def save():
 tmp=OUT.with_suffix('.tmp');tmp.write_text(json.dumps(report,ensure_ascii=False,indent=2),encoding='utf-8');os.replace(tmp,OUT)
save();preds={}
for arm,system,textkey in [('polish',base,'polish'),('english_raw',base,'english'),('english_swapped_vectors',swapped,'english')]:
 parsed=[]
 with torch.no_grad():
  for start in range(0,len(rows),64):parsed.extend(system.language.interpret_batch([x[textkey] for x in rows[start:start+64]]))
 flags=[];groups={};saved=[]
 for row,p in zip(rows,parsed):
  answer=['prawda','fałsz','nieznane'].index(system.answer_parsed(row['facts'],p)['answer']);op=p['operator']==row['operator'];args=p['arguments']==row['arguments'];flag=dict(operator=op,arguments=args,parse=op and args,answer=answer==row['gold'],semantic=op and args and answer==row['gold']);flags.append(flag);g=groups.setdefault(row['group'],dict(n=0,operator=0,arguments=0,parse=0,answer=0,semantic=0));g['n']+=1
  for k,v in flag.items():g[k]+=v
  saved.append(dict(parsed=p,answer=answer,flags=flag))
 total={k:sum(x[k] for x in flags) for k in ['operator','arguments','parse','answer','semantic']};report['arms'][arm]=dict(**total,groups=groups);preds[arm]=saved
 if arm!='polish':
  report['arms'][arm]['comparison_to_polish']={k:dict(lost=sum(a['flags'][k] and not b['flags'][k] for a,b in zip(preds['polish'],saved)),gained=sum(not a['flags'][k] and b['flags'][k] for a,b in zip(preds['polish'],saved))) for k in ['parse','answer','semantic']}
 save();print(json.dumps(dict(arm=arm,n=len(rows),**total)),flush=True)
assert hashlib.sha256(checkpoint.read_bytes()).hexdigest()==sha
(STORE/'predictions.json').write_text(json.dumps(preds,ensure_ascii=False,indent=2),encoding='utf-8');report['status']='completed';report['active_checkpoint_unchanged']=True;save();print('Englishwordvectorswapexperimentcompleted',flush=True)
