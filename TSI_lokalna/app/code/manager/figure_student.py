"""Learned multi-label figure names on exact generic geometric features."""
from pathlib import Path
import json,hashlib
import torch
from torch import nn
from figure_geometry import geometry,NAMES

ROOT=Path(__file__).parent;LABELS=list(NAMES)
class FigureReader(nn.Module):
    def __init__(self):super().__init__();self.layers=nn.Sequential(nn.Linear(13,48),nn.Tanh(),nn.Linear(48,len(LABELS)))
    def forward(self,x):return self.layers(x)

def classify(raw):
    data=geometry(raw);artifact=ROOT/'figure_artifacts';manifest=json.loads((artifact/'manifest.json').read_text(encoding='utf-8'))
    if not manifest['qualified']:return {'status':'not_qualified'}
    checkpoint=artifact/'reader.pt'
    if hashlib.sha256(checkpoint.read_bytes()).hexdigest()!=manifest['sha256']:raise ValueError('Niezgodna suma kontrolna czytnika figur.')
    model=FigureReader();model.load_state_dict(torch.load(checkpoint,map_location='cpu',weights_only=True));model.eval()
    with torch.no_grad():p=model(torch.tensor(data['features'])[None,:]).sigmoid()[0]
    predicted=[label for label,probability in zip(LABELS,p) if probability>=.5];agrees=set(predicted)==set(data['classes']);confidence=min(float(value if value>=.5 else 1-value) for value in p)
    return {'status':'verified' if agrees and confidence>=.9 else 'needs_clarification','predicted':predicted,'teacher':data['classes'],'agrees':agrees,'confidence':confidence,'features':{'vertices':data['n'],'sides':data['n'],'lengths_squared':list(map(str,data['lengths_squared'])),'right_angles':list(map(bool,data['right_angles'])),'parallel_opposite_pairs':list(map(bool,data['parallel_opposite_pairs']))},'scope':'Narzędzie wyznacza cechy geometryczne; uczony czytnik przypisuje wszystkie pasujące nazwy. Nie odczytuje samodzielnie obrazów ani dowolnego opisu.'}
