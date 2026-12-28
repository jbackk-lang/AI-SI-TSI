import json,hashlib,re
from pathlib import Path
import torch
from torch import nn
from foundation_reader import features as whole_features
from physical_units import plain

ROOT=Path(__file__).parent;LABELS=['opposite','adjacent','hypotenuse','sin','cos','tan','cot','unknown']
MEANINGS={'opposite':'Przyprostokątna naprzeciw wybranego kąta ostrego.','adjacent':'Przyprostokątna przyległa do wybranego kąta ostrego.','hypotenuse':'Przeciwprostokątna — bok naprzeciw kąta prostego.','sin':'Sinus: przyprostokątna naprzeciw kąta / przeciwprostokątna.','cos':'Cosinus: przyprostokątna przy kącie / przeciwprostokątna.','tan':'Tangens: przyprostokątna naprzeciw kąta / przyprostokątna przy kącie.','cot':'Cotangens: przyprostokątna przy kącie / przyprostokątna naprzeciw kąta.'}
class TrigReader(nn.Module):
    def __init__(self):super().__init__();self.layers=nn.Sequential(nn.Linear(2048,192),nn.Tanh(),nn.Linear(192,8))
    def forward(self,x):return self.layers(x)

def features(text):
    # Clause-local features avoid treating words across two sentences as a phrase.
    clauses=[part.strip() for part in re.split(r'[.!?]+',text) if part.strip()]
    local=sum((whole_features(clause) for clause in clauses),torch.zeros(1024))
    return torch.cat([whole_features(text),local/local.norm().clamp_min(1)])

def classify(text,artifact=None):
    if not isinstance(text,str) or not 1<=len(text.strip())<=1000:raise ValueError('Podaj opis do 1000 znaków.')
    artifact=Path(artifact or ROOT/'trig_artifacts');manifest=json.loads((artifact/'manifest.json').read_text(encoding='utf-8'))
    if not manifest['qualified']:return {'status':'not_qualified'}
    missing=sorted(set(re.findall(r'[a-z0-9]+',plain(text)))-set(manifest['known_words']))
    if missing:return {'status':'needs_clarification','unknown_words':missing}
    checkpoint=artifact/'reader.pt'
    if hashlib.sha256(checkpoint.read_bytes()).hexdigest()!=manifest['sha256']:raise ValueError('Niezgodna suma wag czytnika trygonometrii.')
    model=TrigReader();model.load_state_dict(torch.load(checkpoint,map_location='cpu',weights_only=True));model.eval()
    with torch.no_grad():p=model(features(text)[None,:]).softmax(-1)[0]
    confidence,index=p.max(0);label=LABELS[int(index)];accepted=label!='unknown' and float(confidence)>=.9
    return {'status':'recognized' if accepted else 'needs_clarification','concept':label if accepted else None,'meaning':MEANINGS.get(label),'confidence':float(confidence),'scope':'Czytnik kontrolowanych opisów ról i ilorazów, a nie dowolnego języka.'}
