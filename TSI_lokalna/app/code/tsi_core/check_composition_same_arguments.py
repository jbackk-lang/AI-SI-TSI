from pathlib import Path
import torch,json,random,string
from system import TSISystem
from language_selector import LanguageSelector
ROOT=Path(__file__).parent;torch.set_num_threads(1);r=random.Random(682917354)
blocked=set()
for path in ROOT.glob('artifacts/**/training_names_seen.json'):blocked.update(json.loads(path.read_text(encoding='utf-8')))
for path in ROOT.glob('artifacts/**/*frozen.json'):
 data=json.loads(path.read_text(encoding='utf-8'))
 if not isinstance(data,list):continue
 for x in data:
  if not isinstance(x,dict):continue
  blocked.update(x[k] for k in ['a','b','query'] if isinstance(x.get(k),str));blocked.update(x.get('arguments',[]));blocked.update(x.get('queries',[]));blocked.update(n for n,v in x.get('facts',[]))
def name():
 for _ in range(10000):
  w=''.join(r.choices(string.ascii_letters+string.digits,k=8))
  if w not in blocked:blocked.add(w);return w
 raise RuntimeError('Names exhausted')
forms={'AND':'Oblicz {a} i {a}.','OR':'Oblicz {a} lub {a}.','XOR':'Oblicz {a} albo {a}.','IMPLIES':'Jeżeli {a}, to {a}.','EQUIV':'Podaj równoważność {a} i {a}.'}
# Gold references ONLY for test, never passed to inference.
def ref(op,s):
 if op in ['AND','OR']:return s
 if op=='XOR':return 2 if s==2 else 1
 return 2 if s==2 else 0
rows=[]
for op,template in forms.items():
 for state in range(3):
  for repeat in range(8):
   a=name()
   for form,footer in [('known',''),('new_footer',' Następnie przedstaw końcowy wynik sprawdzania.'),('new_neutral',' Zapisz odpowiedź bez zmieniania wartości.')]:rows.append({'facts':[(a,state)],'text':template.format(a=a)+footer,'op':op,'arguments':[a,a],'gold':ref(op,state),'group':form+'_'+op})
(ROOT/'artifacts/composition_same_arguments_frozen.json').write_text(json.dumps(rows),encoding='utf-8');report={'scope':'Valid repeated-argument forms; new fullnames blocked tracked training/test sets; reference gold only test','arms':{}}
paths=[ROOT/'artifacts/best/word_lexical_1950.pt',ROOT/'artifacts/composition_replay_comparison/expanded_replay/step_2050.pt']
for path in paths:
 cp=torch.load(path,weights_only=True,map_location='cpu');selector=cp['model_kind'].startswith('language_');model=LanguageSelector.from_checkpoint(path) if selector else TSISystem(path);parsed=[]
 for start in range(0,len(rows),64):parsed.extend((model if selector else model.language).interpret_batch([x['text'] for x in rows[start:start+64]]))
 groups={}
 for row,p in zip(rows,parsed):
  out=model.answer_parsed(row['facts'],p);g=groups.setdefault(row['group'],{'n':0,'exact_parse':0,'answer':0});g['n']+=1;g['exact_parse']+=p['operator']==row['op'] and p['arguments']==row['arguments'];g['answer']+=['prawda','fałsz','nieznane'].index(out['answer'])==row['gold']
 report['arms'][str(path)]=groups;print(str(path),groups,flush=True)
(ROOT.parents[1]/'outputs/TSI_KOMPOZYCJE_POPRAWNE_POWTORZENIA.json').write_text(json.dumps(report,indent=2),encoding='utf-8')
