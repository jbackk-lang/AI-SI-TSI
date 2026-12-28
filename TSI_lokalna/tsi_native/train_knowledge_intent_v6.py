from pathlib import Path
import sys,json,random,hashlib,time,torch
from torch import nn
ROOT=Path((str(__import__('pathlib').Path(__file__).resolve().parents[1] / 'tsi_general')));sys.path.insert(0,str(ROOT))
from conversation_encoder import IntentModel,features as base_features
def features(text):return base_features(text.strip().strip(chr(63)+chr(33)+chr(46)))
torch.set_num_threads(2);torch.manual_seed(216);random.seed(216)
W=Path(__file__).parent/'knowledge-intent-v6';W.mkdir(exist_ok=True)
LABELS=['knowledge','web_lookup','audit','capabilities','other','source_reference','context_summary']
topics=['państwo','komórka','energia','grawitacja','programowanie','demokracja','Wielka Brytania','Kanada','ocean','język','elektryczność','algorytm','fotosynteza','atom','Polska','piramida','temperatura','kultura','historia','kosmos']
patterns={
'knowledge':['co to jest {}','czym jest {}','co wiesz o {}','wyjaśnij pojęcie {}','opowiedz o {}','podaj definicję {}','czego dotyczy {}','what is {}','tell me about {}','explain {}','jak rozumiesz {}','co oznacza {}'],
'web_lookup':['sprawdź w Wiki {}','co to jest {}, sprawdź w Wikipedii','przeczytaj hasło w Wikipedii - {}','wyszukaj w Wikipedii {}','znajdź informacje w internecie o {}','sprawdź w źródłach {}','poszukaj w sieci {}','lookup {} on Wikipedia','read Wikipedia about {}','search the web for {}','znajdź hasło {} w Wiki','wyszukaj informacje o {}'],
'audit':['sprawdź poprzednią odpowiedź','czy twoja odpowiedź jest poprawna','zweryfikuj ostatni wynik','sprawdź swoją odpowiedź','oceń swoją poprzednią wypowiedź','sprawdź to co odpowiedziałeś','check your previous answer','verify your last response','czy dobrze odpowiedziałeś','ponownie sprawdź swoją odpowiedź','skontroluj swoją ostatnią odpowiedź','czy twój ostatni wynik był dobry'],
'capabilities':['co umiesz','jakie masz możliwości','co potrafisz','w czym możesz mi pomóc','co możesz zrobić','jakie zadania wykonujesz','what can you do','what are your capabilities','powiedz jakie masz funkcje','jak możesz pomóc','opisz swoje możliwości','do czego mogę cię użyć'],
'other':['hej','dziękuję','Dodaj dwa do 8','oblicz pochodną x^2','Przeczytaj: Anna daje książkę Markowi.','Streść: Remont potrwa dwa dni.','Kiedy odbędzie się spotkanie?','Komu Anna daje książkę?','Gdzie jest spotkanie?','jakie są dane w dokumencie','Napisz wiadomość: nie przyjdę jutro.','zapamiętaj: termin = piątek','cofnij','nowy temat','T AND U','logika: NOT T','czy Anna ma kota?','read: The meeting is tomorrow.','sumuj osiem i 7','wyznacz całkę x^2','sprawdź równanie x+2=5','czy x^2=4 ma dwa rozwiązania','Jakie znasz narzędzia?','która godzina','czy możesz połączyć się z internetem','wykreśl funkcję x^2','co jest w tym tekście','jakie znasz państwa?','jakie istnieją kraje?','jakie znasz gatunki zwierząt?']}
# Entity-list questions are knowledge requests, not capability questions.
patterns['knowledge']+=['jakie znasz {}','wymień przykłady {}']
patterns['source_reference']=['skąd masz te informacje','podaj źródło tej odpowiedzi','pokaż link do źródła','skąd pochodzi ten tekst','na jakim źródle oparłeś odpowiedź','który artykuł przeczytałeś','gdzie mogę sprawdzić te informacje','podaj adres strony z której korzystasz','wskaż źródło swojej wypowiedzi','z jakiej strony to pochodzi','where did you get this information','show me the source link','what is the source of your answer','cite the source','which article did you read','provide the reference','podaj źródła','pokaż skąd to wiesz']
patterns['context_summary']=['wyjaśnij to prościej','napisz to krócej','skróć poprzednią odpowiedź','streść ten tekst','podsumuj podany materiał','wyjaśnij to prościej w dwóch zdaniach','krócej proszę','przygotuj skrót tego artykułu','streść przeczytane źródło','zrób krótkie podsumowanie','summarize this text','make it shorter','explain that more simply','shorten the previous answer','give me a brief summary','summarise the article','ujmij to zwięźle','opisz to w skrócie']
train=[];dev=[];test=[]
for label,templates in patterns.items():
 for i,template in enumerate(templates):
  if '{}' in template:
   for j,topic in enumerate(topics):
    row={'text':template.format(topic),'label':label}
    (test if j>=17 else dev if j>=14 else train).append(row)
  else:
   row={'text':template,'label':label}
   if label=='other' and template.startswith(('jakie znasz pań','jakie istnieją','jakie znasz gat')):row['label']='knowledge'
   (test if i%6==5 else dev if i%6==4 else train).append(row)
for text in ['co wiesz o Wilkiej Brytani','Jakie znasz państwa?','CO to jest państwo, sprawdz w Wiki','Przeczytaj hasło w Wikipedii - państwo','co to jest państwo']:
 row={'text':text,'label':'web_lookup' if 'Wiki' in text else 'knowledge'}
 if not any(r['text']==text for r in train+dev+test):train.append(row)
for label,templates in patterns.items():
 for template in templates:
  if chr(123) in template:
   for subject in (chr(122)*5,chr(113)*4,chr(116)*6):train.append(dict(text=template.format(subject),label=label))
augmented=[]
for row in train:
 if row['label'] in ('knowledge','web_lookup'):
  for prefix in ('Cześć. ', 'Chciałbym się czegoś dowiedzieć. ', 'Mam pytanie. '):
   augmented.append(dict(text=prefix+row['text'],label=row['label']))
train+=augmented
def pack(rows):return torch.stack([features(r['text']) for r in rows]),torch.tensor([LABELS.index(r['label']) for r in rows])
X,y=pack(train);D,dy=pack(dev);T,ty=pack(test)
model=IntentModel()
old=torch.load(ROOT/'artifacts/dialogue_policy/encoder.pt',weights_only=True,map_location='cpu')['weights']
model.load_state_dict(old)
model.head[-1]=nn.Linear(64,len(LABELS));optimizer=torch.optim.AdamW(model.parameters(),lr=.0008)
sample_weights=torch.tensor([1/(y==v).sum().item() for v in y])
best=-1;start=time.time()
for step in range(1,801):
 model.train();idx=torch.multinomial(sample_weights,32,replacement=True);loss=nn.functional.cross_entropy(model(X[idx]),y[idx]);optimizer.zero_grad();loss.backward();nn.utils.clip_grad_norm_(model.parameters(),1);optimizer.step()
 if step%50==0:
  model.eval()
  with torch.no_grad():score=float((model(D).argmax(-1)==dy).float().mean())
  if score>best:best=score;weights={k:v.clone() for k,v in model.state_dict().items()};chosen=step
  print(json.dumps({'step':step,'dev_accuracy':score,'seconds':round(time.time()-start,1)}),flush=True)
model.load_state_dict(weights);model.eval()
with torch.no_grad():p=model(T).softmax(-1)
rows=[dict(r,prediction=LABELS[int(v.argmax())],confidence=float(v.max()),correct=LABELS[int(v.argmax())]==r['label']) for r,v in zip(test,p)]
torch.save({'weights':weights,'labels':LABELS},W/'model.pt')
meta={'model_id':'tsi-knowledge-routing-v1','labels':LABELS,'threshold':.90,'sha256':hashlib.sha256((W/'model.pt').read_bytes()).hexdigest(),'selected_step':chosen,'train':len(train),'dev':len(dev),'test':len(test),'test_correct':sum(r['correct'] for r in rows),'dev_accuracy':best,'test_used_for_selection':False}
(W/'active.json').write_text(json.dumps(meta,indent=2),encoding='utf-8');(W/'dataset.json').write_text(json.dumps(dict(train=train,dev=dev,test=test),ensure_ascii=False,indent=2),encoding='utf-8');(W/'test.json').write_text(json.dumps(rows,ensure_ascii=False,indent=2),encoding='utf-8')
print(json.dumps(meta),flush=True)
