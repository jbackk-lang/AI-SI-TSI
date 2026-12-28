from pathlib import Path
import hashlib,torch
from torch import nn
from language_selector import LanguageSelector
class LanguageConsistencySelector(LanguageSelector):
 def __init__(self,paths):
  super().__init__(paths);self.gate[0]=nn.Linear(282,64)
 def features(self,texts):
  x,outputs=super().features(texts);extra=[]
  for j in range(len(texts)):
   parsed=[]
   for o,p,t in outputs:
    op=int(o[j].argmax());count=1 if op in [0,6] else 2;ids=p[j].argmax(-1).tolist()[:count];parsed.append((op,[t[j][i][0] for i in ids]))
   a,b=parsed;extra.append([float(len(a[1])==2 and a[1][0]==a[1][1]),float(len(b[1])==2 and b[1][0]==b[1][1]),float(a[0]!=b[0]),float(a[1]!=b[1])])
  return torch.cat([x,torch.tensor(extra,dtype=x.dtype)],-1),outputs
 def load_old_gate(self,state):
  current=self.gate.state_dict()
  for k,v in state.items():
   if k=='0.weight':current[k].zero_();current[k][:,:278]=v
   else:current[k]=v
  self.gate.load_state_dict(current)
 @classmethod
 def from_checkpoint(cls,path):
  cp=torch.load(path,weights_only=True,map_location='cpu')
  if cp.get('model_kind')!='language_consistency_selector':raise ValueError('Wrong consistency selector kind')
  for p,s in zip(cp['expert_paths'],cp['expert_shas']):
   if hashlib.sha256(Path(p).read_bytes()).hexdigest()!=s:raise ValueError('Expert SHA mismatch')
  model=cls(cp['expert_paths']);model.gate.load_state_dict(cp['weights']);model.eval();return model
