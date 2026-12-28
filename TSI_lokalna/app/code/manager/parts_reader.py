import hashlib,json,re
from pathlib import Path
import torch
from torch import nn
from foundation_reader import features
from physical_units import plain

LABELS=['vertex','side','base','height','unknown'];ROOT=Path(__file__).parent
MEANINGS={'vertex':'Wierzchołek — punkt spotkania sąsiednich boków.','side':'Bok — odcinek brzegu łączący kolejne wierzchołki.','base':'Podstawa — bok wybrany jako odniesienie dla wysokości. Nie musi leżeć na dole rysunku.','height':'Wysokość trójkąta — prostopadły odcinek z wierzchołka do prostej zawierającej przeciwległy bok. Może wypaść poza trójkątem.'}
class PartsReader(nn.Module):
    def __init__(self):super().__init__();self.layers=nn.Sequential(nn.Linear(1024,96),nn.Tanh(),nn.Linear(96,5))
    def forward(self,x):return self.layers(x)

def classify(text):
    if not isinstance(text,str) or not 1<=len(text.strip())<=1000:raise ValueError('Podaj opis do 1000 znaków.')
    artifact=ROOT/'parts_artifacts';manifest=json.loads((artifact/'manifest.json').read_text(encoding='utf-8'))
    if not manifest['qualified']:return {'status':'not_qualified'}
    unknown=sorted(set(re.findall(r'[a-z0-9]+',plain(text)))-set(manifest['known_words']))
    if unknown:return {'status':'needs_clarification','unknown_words':unknown,'reason':'Wymagane wyjaśnienie słów spoza tej lekcji.'}
    checkpoint=artifact/'reader.pt'
    if hashlib.sha256(checkpoint.read_bytes()).hexdigest()!=manifest['sha256']:raise ValueError('Niezgodne wagi czytnika części figur.')
    model=PartsReader();model.load_state_dict(torch.load(checkpoint,map_location='cpu',weights_only=True));model.eval()
    with torch.no_grad():p=model(features(text)[None,:]).softmax(-1)[0]
    confidence,index=p.max(0);label=LABELS[int(index)];accepted=label!='unknown' and float(confidence)>=.9
    return {'status':'recognized' if accepted else 'needs_clarification','concept':label if accepted else None,'meaning':MEANINGS.get(label),'confidence':float(confidence),'scope':'Uczony czytnik kontrolowanych opisów ról geometrycznych; nie odczytuje dowolnych zadań.'}
