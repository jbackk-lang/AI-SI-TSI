from pathlib import Path
import sys,torch,json,hashlib,random
from torch import nn
ROOT=Path((str(__import__('pathlib').Path(__file__).resolve().parents[1] / 'tsi_general')));sys.path.insert(0,str(ROOT))
from conversation_encoder import IntentModel,features
from definition_facts import ROLES
torch.set_num_threads(2);torch.manual_seed(217);random.seed(217)
W=Path(__file__).parent/'definition-question-v1';W.mkdir(exist_ok=True)
patterns={
'property':['Jaką cechę ma {}','Co musi mieć {}','Jaką własność posiada {}','Co posiada {}','Czym musi się cechować {}','Jakie cechy ma {}','Jaką cechę muszą mieć ciała żeby działało między nimi przyciąganie grawitacyjne','Jaką cechę mają te obiekty'],
'participants':['Co na siebie oddziałuje','Co się przyciąga','Jakie obiekty się przyciągają','Między czym zachodzi to zjawisko','Pomiędzy jakimi obiektami działa {}','Jakich ciał dotyczy {}','Co na siebie działa','Między czym występuje {}'],
'purpose':['Do czego służy {}','Jakie zastosowanie ma {}','W jakim celu używa się {}','Do czego jest przeznaczony {}','Jaki jest cel używania {}','Do czego wykorzystuje się {}','Jakie zadanie spełnia {}','Po co stosuje się {}'],
'composition':['Z czego składa się {}','Z czego jest złożony {}','Co wchodzi w skład {}','Jakie składniki tworzą {}','Z jakich części składa się {}','Co tworzy {}','Jaką budowę ma {}','Z jakich elementów powstaje {}'],
'condition':['Pod jakim warunkiem zachodzi {}','Kiedy występuje {}','Kiedy zachodzi to zjawisko','Jaki warunek musi być spełniony','W jakich okolicznościach zachodzi {}','Kiedy działa {}','Od jakiego warunku zależy {}','Co musi się wydarzyć aby zaszło {}'],
'other':['Co to jest {}','Jakie znasz państwa','Podaj definicję {}','Co wiesz o {}','Sprawdź w Wiki {}','słownik: {}','Wyjaśnij to prościej','Chodzi mi o kraj a nie grupę osób','Czy to jest prawda','Czy {} jest państwem','Jakie masz możliwości','Przeczytaj: Jan ma kota','Oblicz dwa plus osiem','nowy temat','Skąd masz informacje','Czy grawitacja jest silna']}
subjects=['obiekt','urządzenie','zjawisko','ciało','substancja','materiał','przyrząd','układ','element','narzędzie','proces','struktura','organizm','mechanizm','twór','człowiek','siła','ciecz','gaz','model']
train=[];dev=[];test=[]
for role,templates in patterns.items():
 for i,t in enumerate(templates):
  if '{}' in t:
   for j,word in enumerate(subjects):
    (train if j<14 else dev if j<17 else test).append({'text':t.format(word),'role':role})
  else:(test if i%6==5 else dev if i%6==4 else train).append({'text':t,'role':role})
def pack(rows):return torch.stack([features(r['text']) for r in rows]),torch.tensor([ROLES.index(r['role']) for r in rows])
X,y=pack(train);D,dy=pack(dev);T,ty=pack(test);m=IntentModel();m.load_state_dict(torch.load(ROOT/'artifacts/dialogue_policy/encoder.pt',weights_only=True)['weights']);m.head[-1]=nn.Linear(64,len(ROLES));opt=torch.optim.AdamW(m.parameters(),lr=.001)
best=-1;sampling=torch.tensor([1/(y==v).sum().item() for v in y])
for step in range(1,601):
 m.train();idx=torch.multinomial(sampling,32,True);loss=nn.functional.cross_entropy(m(X[idx]),y[idx]);opt.zero_grad();loss.backward();opt.step()
 if step%50==0:
  m.eval()
  with torch.no_grad():score=float((m(D).argmax(-1)==dy).float().mean())
  if score>best:best=score;chosen=step;weights={k:v.clone() for k,v in m.state_dict().items()}
m.load_state_dict(weights);m.eval()
with torch.no_grad():p=m(T).softmax(-1)
rows=[dict(r,predicted=ROLES[int(v.argmax())],confidence=float(v.max()),correct=ROLES[int(v.argmax())]==r['role']) for r,v in zip(test,p)]
torch.save({'weights':weights},W/'model.pt');meta={'model_id':'tsi-definition-question-v1','sha256':hashlib.sha256((W/'model.pt').read_bytes()).hexdigest(),'selected_step':chosen,'train':len(train),'dev':len(dev),'test':len(test),'test_correct':sum(r['correct'] for r in rows),'dev_accuracy':best,'scope':'question role only; source spans supplied by explicit linguistic relation matrix'}
(W/'active.json').write_text(json.dumps(meta,indent=2),encoding='utf-8');(W/'test.json').write_text(json.dumps(rows,ensure_ascii=False,indent=2),encoding='utf-8');(W/'dataset.json').write_text(json.dumps(dict(train=train,dev=dev,test=test),ensure_ascii=False,indent=2),encoding='utf-8');print(json.dumps(meta),flush=True)
