"""Trainable small TSI skill selector. It does not replace or retrain H512."""
import re,hashlib,json,unicodedata
from pathlib import Path
import torch
from torch import nn
DIM=4096
OPS=['add','subtract_from','multiply','divide','multiply_add','multiply_subtract','add_multiply','subtract_divide','change']
def feature(texts):
 x=torch.zeros(len(texts),DIM)
 for i,text in enumerate(texts):
  from number_words import normalize
  text=normalize(text)
  t=''.join(c for c in unicodedata.normalize('NFKD',text.casefold().replace('ł','l')) if not unicodedata.combining(c));t=re.sub(r'-?\d+(?:[.,]\d+)?',' NUM ',t)
  words=re.findall(r'[a-z]+',t);tokens=words+['@'+a+'_'+b for a,b in zip(words,words[1:])]+['#'+w[j:j+3] for w in words for j in range(max(0,len(w)-2))]
  for token in tokens:x[i,int.from_bytes(hashlib.blake2b(token.encode(),digest_size=4).digest(),'little')%DIM]+=1
 return x/x.norm(dim=1,keepdim=True).clamp_min(1)
class Head(nn.Module):
 def __init__(self,n):super().__init__();self.layers=nn.Sequential(nn.Linear(DIM,64),nn.ReLU(),nn.Linear(64,n))
 def forward(self,x):return self.layers(x)
class SkillHead:
 def __init__(self,root):
  root=Path(root);meta=json.loads((root/'artifacts/skills/active.json').read_text());path=root/meta['checkpoint']
  if hashlib.sha256(path.read_bytes()).hexdigest()!=meta['sha256']:raise ValueError('Nieprawidłowa suma modelu umiejętności.')
  cp=torch.load(path,map_location='cpu',weights_only=True);self.labels=cp['labels'];self.model=Head(len(self.labels));self.model.load_state_dict(cp['weights']);self.model.eval();self.model_id=meta['model_id']
  self.reference=feature(cp['training_texts']);self.threshold=.60
 @torch.inference_mode()
 def predict(self,text):
  vector=feature([text]);p=self.model(vector).softmax(-1)[0];value,index=p.max(0)
  return {'label':self.labels[int(index)],'confidence':float(value),'similarity':float((vector@self.reference.T).max()),'model_id':self.model_id}
