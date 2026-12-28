"""Experimental learned clause roles + explicit composition, isolated from production.
Fresh wording families held out; all test combinations fixed before training.
"""
import sys,json,copy,hashlib,random
from pathlib import Path
ROOT=Path(__file__).parent
sys.path.insert(0,str(ROOT))
import torch
from torch import nn
from foundation_reader import features
torch.set_num_threads(2);torch.manual_seed(161045);rng=random.Random(161045)
OUT=ROOT/'role_matrix_training_artifacts_v1';OUT.mkdir(exist_ok=False)
SIDES=['przyprostokątna naprzeciw kąta','przyprostokątna przy kącie','przeciwprostokątna']
TEMPLATES={
'train': [('Licznik to {}','Mianownik to {}'),('W liczniku jest {}','W mianowniku jest {}'),
('U góry ilorazu jest {}','Na dole ilorazu jest {}'),('Licznikiem jest {}','Mianownikiem jest {}'),
('W liczniku stoi {}','W mianowniku stoi {}'),('Na górze ułamka jest {}','Na dole ułamka jest {}'),
('Licznik ilorazu: {}','Mianownik ilorazu: {}'),('Jako licznik wybieramy {}','Jako mianownik wybieramy {}')],
'dev':[('Licznik ułamka to {}','Mianownik ułamka to {}'),('W górnej części ułamka jest {}','W dolnej części ułamka jest {}')],
'fresh':[('Górę ułamka zajmuje {}','Dół ułamka zajmuje {}'),('Jako licznik występuje {}','Jako mianownik występuje {}'),
('Licznikiem ułamka jest {}','Mianownikiem ułamka jest {}')]}
sets={k:[{'text':pattern.format(side),'role':role,'side':s,'label':role*3+s} for pair in pairs for role,pattern in enumerate(pair) for s,side in enumerate(SIDES)] for k,pairs in TEMPLATES.items()}
protocol={'seed':161045,'steps':800,'sets':sets,'selection':'DEV exact joint role/side accuracy then confidence; fresh once after checkpoint selection',
'scope':'Synthetic two-clause ratios; clause boundaries explicit. No general arithmetic or unrestricted language learning.'}
(OUT/'protocol.json').write_text(json.dumps(protocol,ensure_ascii=False,indent=2),encoding='utf-8')
X={k:torch.stack([features(r['text']) for r in rows]) for k,rows in sets.items()}
Y={k:torch.tensor([r['label'] for r in rows]) for k,rows in sets.items()}
model=nn.Sequential(nn.Linear(1024,96),nn.Tanh(),nn.Linear(96,6))
optimizer=torch.optim.AdamW(model.parameters(),lr=.003)
def evaluate(split):
 with torch.no_grad():p=model(X[split]).softmax(-1)
 records=[dict(r,predicted=int(v.argmax()),confidence=float(v.max()),correct=int(v.argmax())==r['label']) for r,v in zip(sets[split],p)]
 return {'correct':sum(r['correct'] for r in records),'n':len(records),'rows':records}
best=None;score=(-1,-1)
for step in range(1,801):
 loss=nn.functional.cross_entropy(model(X['train']),Y['train']);optimizer.zero_grad();loss.backward();optimizer.step()
 if step%50:continue
 dev=evaluate('dev');key=(dev['correct'],sum(r['confidence'] for r in dev['rows'] if r['correct']))
 if key>score:best=copy.deepcopy(model.state_dict());score=key;selected=step
model.load_state_dict(best);dev=evaluate('dev');fresh=evaluate('fresh')
# Compose both clause orders, including invalid ratios: reciprocal or identity
# is never silently mapped to a known trigonometric function.
mapping={(0,2):'sin',(1,2):'cos',(0,1):'tan',(1,0):'cot'}
records=[]
for pair_index in range(len(TEMPLATES['fresh'])):
 for numerator in range(3):
  for denominator in range(3):
   for reverse in (False,True):
    a=fresh['rows'][pair_index*6+numerator];b=fresh['rows'][pair_index*6+3+denominator]
    rows=[a,b] if not reverse else [b,a];slots={};valid=True
    for r in rows:
     role,side=divmod(r['predicted'],3)
     if role in slots:valid=False
     slots[role]=side
    prediction=mapping.get((slots.get(0),slots.get(1)),'unsupported') if valid else 'needs_clarification'
    expected=mapping.get((numerator,denominator),'unsupported')
    accepted=valid and min(r['confidence'] for r in rows)>=.9
    records.append({'text':'. '.join(r['text'] for r in rows)+'.','expected':expected,'predicted':prediction,'accepted':accepted,'correct':prediction==expected})
checkpoint=OUT/'candidate.pt';torch.save(best,checkpoint)
report={'selected_step':selected,'dev':dev,'fresh_clauses':fresh,
'composed':{'correct':sum(r['correct'] for r in records),'n':len(records),'accepted_correct':sum(r['correct'] and r['accepted'] for r in records),'wrong_accepted':sum(not r['correct'] and r['accepted'] for r in records),'rows':records},
'production_changed':False,'sha256':hashlib.sha256(checkpoint.read_bytes()).hexdigest(),
'limitations':'27 clause pairs tested in both orders (54 rows); share 18 fresh clauses and known side descriptions. This is a small synthetic test, not 54 independent word problems.'}
(OUT/'report.json').write_text(json.dumps(report,ensure_ascii=False,indent=2),encoding='utf-8')
print(json.dumps({'dev':[dev['correct'],dev['n']],'fresh_clauses':[fresh['correct'],fresh['n']],'composed':{k:v for k,v in report['composed'].items() if k!='rows'}}),flush=True)
