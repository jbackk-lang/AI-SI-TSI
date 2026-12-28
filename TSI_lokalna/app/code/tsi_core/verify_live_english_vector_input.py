from pathlib import Path
import torch,json,random,hashlib
from system import TSISystem
ROOT=Path(__file__).parent;OUT=ROOT.parents[1]/'outputs/TSI_ANGIELSKIE_WEJSCIE_AKTYWNE_TEST.json'
if OUT.exists():raise RuntimeError('Existing verification inspect before duplicate')
torch.set_num_threads(1);m=TSISystem();config=json.loads((ROOT/'active_system.json').read_text(encoding='utf-8'));checkpoint=ROOT/config['language_checkpoint'];sha=hashlib.sha256(checkpoint.read_bytes()).hexdigest()
from word_english_vectors import PL_EN
from word_language import tokenize
blocked=set(json.loads((ROOT/'artifacts/composition_contract_v2_corrected/blocked_names_before_training.json').read_text(encoding='utf-8')))|set(PL_EN)|set(PL_EN.values())
for path in ROOT.glob('artifacts/**/training_names_seen.json'):
 v=json.loads(path.read_text(encoding='utf-8-sig'))
 if isinstance(v,list):blocked.update(x for x in v if isinstance(x,str))
r=random.Random(674192835);seen=set();abc='abcdefghijklmnopqrstuvwxyzABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789'
def fresh():
 for _ in range(10000):
  n=''.join(r.choices(abc,k=r.choice([4,8,12])))
  if n not in blocked and n not in seen:seen.add(n);return n
 raise RuntimeError('Names exhausted')
patterns={'NOT':'Podaj negację {a}.','AND':'Oblicz {a} i {b}.','OR':'Oblicz {a} lub {b}.','XOR':'Oblicz {a} albo {b}.','IMPLIES':'Jeżeli {a}, to {b}.','EQUIV':'Podaj równoważność {a} i {b}.','READ':'Podaj wartość {a}.'}
def translate(text):
 pieces=[];offset=0
 for word,start,end in tokenize(text):pieces.extend([text[offset:start],PL_EN.get(word,word)]);offset=end
 pieces.append(text[offset:]);return ''.join(pieces)
rows=[];losses=0
for op,template in patterns.items():
 for av in range(3):
  for bv in range(3):
   a=fresh();b=fresh()
   for order in range(2):
    facts=[(a,av),(b,bv)];facts=facts[::-1] if order else facts;text=template.format(a=a,b=b);english=translate(text);pl=m.reply(facts,text);en=m.reply(facts,english,language='en');good=pl['answer']==en['answer'] and pl['parsed']==en['parsed'];losses+=not good;rows.append(dict(facts=facts,polish=text,english=english,polish_result=pl,english_result=en,identical=good))
assert losses==0;assert hashlib.sha256(checkpoint.read_bytes()).hexdigest()==sha
report=dict(n=len(rows),losses=losses,all9statepairs=True,bothorders=True,fresh_names=True,defaultPolishunchanged=True,activecheckpointunchanged=True,english_frontend='Explicitknownwordvectoraliases, no Englishtraining or generaltranslator',rows=rows)
OUT.write_text(json.dumps(report,ensure_ascii=False,indent=2),encoding='utf-8');print(json.dumps({k:v for k,v in report.items() if k!='rows'}),flush=True)
