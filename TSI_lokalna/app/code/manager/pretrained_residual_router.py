"""Task-adapted Polish encoder learns a residual to a frozen manager."""
import torch
import polish_semantics
from transformer_intent import build_model
from full_coverage import DirectRouter,sha

class PretrainedResidualRouter(torch.nn.Module):
 def __init__(self,cp):
  super().__init__();assert cp['kind']=='PretrainedResidualIntent'
  self.alpha=cp['alpha'];self.temperature=cp['temperature']
  spec=cp['encoder'];assert sha(spec['path']+'/model.safetensors')==spec['weights_sha256']
  self.tokenizer,self.adapted,_=build_model(spec);self.adapted.load_state_dict(cp['delta'],strict=False)
  source=cp['source_manager'];assert sha(source['checkpoint'])==source['sha256']
  parent=torch.load(source['checkpoint'],weights_only=True,map_location='cpu')
  if source['model_kind']=='direct_neural':
   self.parent=DirectRouter(parent['word_index']);self.parent.load_state_dict(parent['weights'])
  elif source['model_kind']=='learned_ensemble':
   from learned_ensemble import LearnedEnsemble
   self.parent=LearnedEnsemble(parent)
  else:raise ValueError('Unsupported source manager')
  self.eval()
  for p in self.parameters():p.requires_grad_(False)
 def tokenize(self,text):return self.parent.tokenize(text)
 def run(self,texts):
  for text in texts:self.tokenize(text)
  parts=[]
  with torch.no_grad():
   for start in range(0,len(texts),16):
    batch=texts[start:start+16];inputs=self.tokenizer(batch,padding=True,truncation=True,max_length=192,return_tensors='pt')
    correction=self.adapted(**inputs).logits
    parts.append(self.parent.run(batch)[0]/self.temperature+self.alpha*correction)
  return torch.cat(parts),None
