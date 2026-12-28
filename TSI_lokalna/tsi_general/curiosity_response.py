"""Recognize a reply to a clarification already asked by TSI."""
from functools import lru_cache
import hashlib
import re

LABELS=('yes','no','uncertain','unavailable','other')


def features(text):
    import torch
    text=' '+' '.join(re.findall(r'[^\W_]+',text.casefold()))+' '
    v=torch.zeros(512)
    for n in (2,3,4):
        for i in range(len(text)-n+1):
            key=hashlib.blake2s(text[i:i+n].encode(),digest_size=2).digest()
            v[int.from_bytes(key,'little')%len(v)]+=1
    return torch.nn.functional.normalize(v,dim=0)


def new_model():
    from torch import nn
    return nn.Sequential(nn.Linear(512,24),nn.ReLU(),nn.Linear(24,len(LABELS)))


@lru_cache(maxsize=1)
def load_model(path):
    import torch
    model=new_model()
    model.load_state_dict(torch.load(path,map_location='cpu',weights_only=True))
    return model.eval()


def classify(model,text):
    import torch
    if not 1<=len(text.split())<=9 or '?' in text:
        return 'other'
    with torch.inference_mode():
        conf,label=model(features(text)).softmax(0).max(0)
    return LABELS[int(label)] if conf>=.85 else 'other'
