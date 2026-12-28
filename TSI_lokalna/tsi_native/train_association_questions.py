from pathlib import Path
import sys,json,hashlib,random,torch
from torch import nn
ROOT=Path((str(__import__('pathlib').Path(__file__).resolve().parents[1] / 'tsi_general')));sys.path.insert(0,str(ROOT))
from conversation_encoder import IntentModel,features
torch.set_num_threads(2);torch.manual_seed(218);random.seed(218)
W=Path(__file__).parent/'association-questions-v1';W.mkdir(exist_ok=True)
LABELS=['membership','connection','comparison','other']
patterns={
'membership':['Czy {a} jest {b}','Czy {a} nie jest {b}','Czy {a} to {b}','Sprawdź czy {a} jest {b}','Is {a} a {b}','Is {a} an {b}'],
'connection':['Co łączy {a} i {b}','Co mają wspólnego {a} i {b}','Jaki jest związek między {a} a {b}','Powiąż {a} i {b}','Skojarz {a} i {b}','What connects {a} and {b}'],
'comparison':['Czym różni się {a} od {b}','Porównaj {a} i {b}','Porównaj {a} z {b}','Jakie są różnice między {a} a {b}','Compare {a} and {b}','How does {a} differ from {b}'],
'other':['Co to jest {a}','słownik: {a}','Jaką cechę ma {a}','Do czego służy {a}','Wyznacz pochodną x^2','Dodaj 3 i 7','Przeczytaj: Anna ma kota.','Kiedy jest spotkanie','Sprawdź swoją odpowiedź','Co wiesz o {a}','Jakie znasz państwa','Co się przyciąga','Podaj definicję {a}','Co oznacza {a}','Powiedz coś o {a}','Czy można obliczyć {a}','Czy {a} jest {b} i czymś innym','Czy {a} jest {b} pod warunkiem że pada','Jeśli {a} jest {b} to policz 3+4']}
words=['obiekt','pojazd','samolot','zwierzę','przyrząd','urządzenie','substancja','organizm','materiał','ciecz','siła','energia','narzędzie','zjawisko','element','struktura','układ','mechanizm','proces','model','ryba','budowla','drzewo','ssak','instrument','robot','gaz','ciało']
train=[];dev=[];test=[]
for label,templates in patterns.items():
 for i,template in enumerate(templates):
  if '{' not in template:
   (test if i%6==5 else dev if i%6==4 else train).append({'text':template,'label':label});continue
  for j,a in enumerate(words):
   b=words[(j*5+3)%len(words)];row={'text':template.format(a=a,b=b),'label':label}
   (train if j<20 else dev if j<24 else test).append(row)
def pack(rows):return torch.stack([features(r['text'].strip(' ?!.')) for r in rows]),torch.tensor([LABELS.index(r['label']) for r in rows])
X,y=pack(train);D,dy=pack(dev);T,ty=pack(test)
m=IntentModel();m.load_state_dict(torch.load(ROOT/'artifacts/dialogue_policy/encoder.pt',map_location='cpu',weights_only=True)['weights']);m.head[-1]=nn.Linear(64,len(LABELS));opt=torch.optim.AdamW(m.parameters(),lr=.001)
sampling=torch.tensor([1/(y==v).sum().item() for v in y]);best=-1
for step in range(1,801):
 m.train();idx=torch.multinomial(sampling,32,True);loss=nn.functional.cross_entropy(m(X[idx]),y[idx]);opt.zero_grad();loss.backward();opt.step()
 if step%100==0:
  m.eval()
  with torch.no_grad():score=float((m(D).argmax(-1)==dy).float().mean())
  if score>best:best=score;chosen=step;weights={k:v.clone() for k,v in m.state_dict().items()}
  print(json.dumps({'step':step,'dev_accuracy':score}),flush=True)
m.load_state_dict(weights);m.eval()
with torch.no_grad():p=m(T).softmax(-1)
rows=[dict(r,predicted=LABELS[int(v.argmax())],confidence=float(v.max()),correct=LABELS[int(v.argmax())]==r['label']) for r,v in zip(test,p)]
torch.save({'weights':weights,'labels':LABELS},W/'model.pt');meta={'model_id':'tsi-association-questions-v1','sha256':hashlib.sha256((W/'model.pt').read_bytes()).hexdigest(),'selected_step':chosen,'train':len(train),'dev':len(dev),'test':len(test),'test_correct':sum(r['correct'] for r in rows),'dev_accuracy':best,'scope':'question kind, not semantic truth','test_used_for_selection':False}
for name,value in [('active.json',meta),('dataset.json',dict(train=train,dev=dev,test=test)),('test.json',rows)]:
 (W/name).write_text(json.dumps(value,ensure_ascii=False,indent=2),encoding='utf-8')
print(json.dumps(meta),flush=True)
