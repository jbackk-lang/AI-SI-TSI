from pathlib import Path
import hashlib,torch
from torch import nn
from system import TSISystem
class ParserQuality(nn.Module):
 def __init__(self,path,mode='context'):
  super().__init__();self.path=str(path);self.mode=mode;self.system=TSISystem(path);self.hidden=None
  for p in self.system.language.parameters():p.requires_grad_(False)
  for p in self.system.reasoning.logic.parameters():p.requires_grad_(False)
  self.system.language.context.register_forward_hook(lambda m,i,o:setattr(self,'hidden',torch.cat([o[1][-2],o[1][-1]],-1)))
  self.judge=nn.Sequential(nn.Linear(140 if mode=='context' else 4,16),nn.Tanh(),nn.Linear(16,2));nn.init.zeros_(self.judge[-1].weight);nn.init.zeros_(self.judge[-1].bias)
 def features(self,texts):
  with torch.no_grad():
   o,p,t=self.system.language(texts);op=o.softmax(-1);ap=p.softmax(-1);conf=ap.max(-1).values;entropy=-(ap*ap.clamp_min(1e-8).log()).sum(-1);dup=[];simple=[]
   for j in range(len(texts)):
    unary=int(o[j].argmax()) in [0,6];ids=p[j].argmax(-1).tolist();duplicate=float(not unary and t[j][ids[0]][0]==t[j][ids[1]][0]);dup.append([duplicate]);simple.append([float(op[j].max()),float(conf[j,:1 if unary else 2].min()),float(entropy[j,:1 if unary else 2].max()),duplicate])
    if unary:conf[j,1]=0;entropy[j,1]=0
   x=torch.cat([self.hidden,op,conf,entropy,torch.tensor(dup)],-1) if self.mode=='context' else torch.tensor(simple)
  return x,(o,p,t)
 @classmethod
 def from_checkpoint(cls,path):
  cp=torch.load(path,weights_only=True,map_location='cpu')
  if cp.get('model_kind')!='parser_quality':raise ValueError('Wrong quality checkpoint kind')
  if hashlib.sha256(Path(cp['parser_path']).read_bytes()).hexdigest()!=cp['parser_sha']:raise ValueError('Parser SHA mismatch')
  model=cls(cp['parser_path'],cp['feature_mode']);model.judge.load_state_dict(cp['weights']);model.threshold=cp.get('threshold');return model
