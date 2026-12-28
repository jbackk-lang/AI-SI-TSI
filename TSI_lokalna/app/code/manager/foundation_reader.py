"""Small learned reader of elementary descriptions, separate from the TSI core."""
import hashlib,json,re
from pathlib import Path
import torch
from torch import nn
from physical_units import plain

LABELS=['point','line','ray','segment','angle','unknown']
WIDTH=1024
ROOT=Path(__file__).parent

def features(text):
    if not isinstance(text,str) or not 1<=len(text.strip())<=1000:raise ValueError('Podaj opis długości od 1 do 1000 znaków.')
    words=re.findall(r'[a-z0-9]+',plain(text));parts=[]
    for n in (1,2,3):parts+=['w:'+' '.join(words[i:i+n]) for i in range(len(words)-n+1)]
    for word in words:
        word='^'+word+'$'
        for n in (3,4,5):parts+=['c:'+word[i:i+n] for i in range(max(0,len(word)-n+1))]
    x=torch.zeros(WIDTH)
    for part in parts:
        h=hashlib.blake2b(part.encode(),digest_size=8).digest();x[int.from_bytes(h[:4],'little')%WIDTH]+=1 if h[4]%2 else -1
    return x/x.norm().clamp_min(1)

class Reader(nn.Module):
    def __init__(self):
        super().__init__();self.layers=nn.Sequential(nn.Linear(WIDTH,96),nn.Tanh(),nn.Linear(96,len(LABELS)))
    def forward(self,x):return self.layers(x)

def classify(text,artifact=None):
    artifact=Path(artifact or ROOT/'foundation_artifacts')
    manifest=json.loads((artifact/'manifest.json').read_text(encoding='utf-8'))
    if not manifest['qualified']:return {'status':'not_qualified','reason':'Czytnik nie przeszedł sprawdzianu.'}
    if not isinstance(text,str) or not 1<=len(text.strip())<=1000:raise ValueError('Podaj opis długości od 1 do 1000 znaków.')
    unknown=sorted(set(re.findall(r'[a-z0-9]+',plain(text)))-set(manifest['known_words']))
    if unknown:return {'status':'needs_clarification','concept':None,'unknown_words':unknown,'reason':'Te słowa nie wystąpiły w lekcji czytnika. Wymagają osobnego wyjaśnienia znaczenia.','method':'vocabulary_scope_guard'}
    checkpoint=artifact/'reader.pt'
    if hashlib.sha256(checkpoint.read_bytes()).hexdigest()!=manifest['sha256']:raise ValueError('Niezgodna suma kontrolna czytnika.')
    model=Reader();model.load_state_dict(torch.load(checkpoint,map_location='cpu',weights_only=True));model.eval()
    with torch.no_grad():probabilities=model(features(text)[None,:]).softmax(-1)[0]
    value,index=probabilities.max(0);label=LABELS[int(index)]
    accepted=float(value)>=.9 and label!='unknown'
    return {'status':'recognized' if accepted else 'needs_clarification','concept':label if accepted else None,'confidence':float(value),'method':'trained_elementary_description_reader','scope':'Syntetyczne opisy podstawowych pojęć; pewność sieci nie jest dowodem poprawnego odczytania dowolnego tekstu.'}
