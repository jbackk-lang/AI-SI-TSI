"""Check the order and presence of components in selected ratio definitions."""
from functools import lru_cache
import re

REFERENCES={
 'gęstość':(r'\bmas\w*',r'\bobjętoś\w*','masę','objętość'),
 'prędkość średnia':(r'\bdrog\w*',r'\bczas\w*','drogę','czas'),
 'ciśnienie':(r'\bsił\w*',r'\b(?:pol\w*|powierzchni\w*)','siłę nacisku','pole powierzchni'),
 'przyspieszenie średnie':(r'\bprędkoś\w*',r'\bczas\w*','zmianę prędkości','czas, w którym nastąpiła zmiana'),
 'częstotliwość':(r'\b(?:cykl\w*|drga\w*|okres\w*)',r'\bczas\w*','liczbę cykli','czas ich trwania'),
 'opór elektryczny':(r'\bnapięci\w*',r'\b(?:natężeni\w*|prąd\w*)','napięcie','natężenie prądu'),
 'przepływ objętościowy':(r'\bobjętoś\w*',r'\bczas\w*','objętość','czas przepływu'),
 'moc':(r'\b(?:prac\w*|energi\w*)',r'\bczas\w*','pracę lub energię','czas'),
}
LABELS=('trafne','niepełne','odwrócone','inne')
RATIO=re.compile(r'stosun\w*|iloraz\w*|podziel\w*|dziel\w*|na jednostk\w*|/')

def features(spec,text):
    import torch
    t=text.casefold()
    a,b=(re.search(pattern,t) for pattern in spec[:2])
    forward=bool(a and b and a.start()<b.start())
    backward=bool(a and b and b.start()<a.start())
    fronted=re.search(r'\bprzez\s+(.+?)\s+dzielimy\s+(.+)',t)
    if fronted and a and b:
        denominator,numerator=fronted.groups()
        forward=bool(re.search(spec[0],numerator) and re.search(spec[1],denominator))
        backward=bool(re.search(spec[1],numerator) and re.search(spec[0],denominator))
    relation=bool(RATIO.search(t))
    if re.search(r'\b(?:razy|pomnożon\w*|suma|różnica)\b',t):
        relation=False
    if 'zmian' in spec[2] and not re.search(r'\b(?:zmian\w*|przyrost\w*|różnic\w*)',t):
        relation=False
    if spec[2]=='liczbę cykli' and not re.search(r'\b(?:liczb\w*|ile|iloś\w*)',t):
        relation=False
    return torch.tensor([bool(a),bool(b),forward,backward,relation],dtype=torch.float32)

def model():
    from torch import nn
    return nn.Sequential(nn.Linear(5,12),nn.ReLU(),nn.Linear(12,len(LABELS)))

@lru_cache(maxsize=1)
def load(path):
    import torch
    m=model()
    m.load_state_dict(torch.load(path,map_location='cpu',weights_only=True))
    return m.eval()

def assess(m,spec,text):
    import torch
    with torch.inference_mode():
        return LABELS[int(m(features(spec,text)).argmax())]
