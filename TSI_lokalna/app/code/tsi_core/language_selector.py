from pathlib import Path
import hashlib
import torch
from torch import nn
from system import TSISystem
from language import LANGUAGE_OPERATORS
class LanguageSelector(nn.Module):
 def __init__(self,paths):
  super().__init__();self.paths=list(map(str,paths));self.systems=[TSISystem(p) for p in paths];self.gate=nn.Sequential(nn.Linear(278,64),nn.Tanh(),nn.Linear(64,2));nn.init.zeros_(self.gate[-1].weight);nn.init.zeros_(self.gate[-1].bias)
  for system in self.systems:
   for parameter in system.language.parameters():parameter.requires_grad_(False)
  if len({system.reasoning.base.checkpoint_sha256 for system in self.systems})!=1:raise ValueError('Selector experts do not share the same base SHA')
  for system in self.systems:
   for parameter in system.reasoning.logic.parameters():parameter.requires_grad_(False)
  self.hidden={}
  for i,system in enumerate(self.systems):system.language.context.register_forward_hook(lambda module,inputs,output,i=i:self.hidden.update({i:torch.cat([output[1][-2],output[1][-1]],-1)}))
 @classmethod
 def from_checkpoint(cls,path):
  cp=torch.load(path,weights_only=True,map_location='cpu')
  if cp.get('model_kind')=='language_consistency_selector':
   from language_consistency_selector import LanguageConsistencySelector
   return LanguageConsistencySelector.from_checkpoint(path)
  if cp.get('model_kind')!='language_selector':raise ValueError('Wrong selector checkpoint kind')
  if len(cp['expert_paths'])!=2 or len(cp['expert_shas'])!=2:raise ValueError('Wrong expert contract')
  for source,expected in zip(cp['expert_paths'],cp['expert_shas']):
   if hashlib.sha256(Path(source).read_bytes()).hexdigest()!=expected:raise ValueError('Selector expert SHA mismatch')
  model=cls(cp['expert_paths']);model.gate.load_state_dict(cp['weights']);model.eval();return model
 def features(self,texts):
  outputs=[];parts=[]
  with torch.no_grad():
   for i,system in enumerate(self.systems):
    system.language.eval();o,p,t=system.language(texts);prob=p.softmax(-1);parts.extend([self.hidden[i],o.softmax(-1),prob.max(-1).values,-(prob*prob.clamp_min(1e-8).log()).sum(-1)]);outputs.append((o,p,t))
  return torch.cat(parts,-1),outputs
 def interpret_batch(self,texts):
  features,outputs=self.features(texts)
  with torch.no_grad():choices=self.gate(features).argmax(-1).tolist()
  parsed=[]
  for j,choice in enumerate(choices):
   o,p,t=outputs[choice];op=LANGUAGE_OPERATORS[int(o[j].argmax())];count=1 if op in ['READ','NOT'] else 2;indices=p[j].argmax(-1).tolist()[:count]
   parsed.append(dict(operator=op,arguments=[t[j][i][0] for i in indices],selected_expert=choice))
  return parsed
 def interpret(self,text):return self.interpret_batch([text])[0]
 def answer_parsed(self,facts,parsed):
  system=self.systems[parsed['selected_expert']];op=parsed['operator'];args=parsed['arguments']
  result=system.reasoning.base.reply(facts,args[0]) if op=='READ' else system.reasoning.reply(facts,[op,args[0]] if op=='NOT' else [op,args[0],args[1]])
  return dict(answer=result['answer'],parsed=parsed,scope='learned choice of frozen instruction parsers',verified=False)
 def reply(self,facts,text):return self.answer_parsed(facts,self.interpret(text))
