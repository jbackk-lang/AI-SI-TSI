"""Local inference: frozen learned components, numerical mixture, no text rules."""
import torch
from full_coverage import DirectRouter,sha
from contextual_study import VectorReadout
from polish_semantics import PolishVectors

class LearnedEnsemble(torch.nn.Module):
 def __init__(self,checkpoint):
  super().__init__();cp=checkpoint
  assert cp['kind']=='LearnedEnsemble'
  self.alpha=cp['alpha'];self.beta=cp['beta'];self.temperature=cp['temperature']
  source=cp['source_manager'];assert source['model_kind']=='direct_neural'
  assert sha(source['checkpoint'])==source['sha256']
  parent=torch.load(source['checkpoint'],weights_only=True,map_location='cpu')
  self.parent=DirectRouter(parent['word_index']);self.parent.load_state_dict(parent['weights'])
  assert sha(cp['experience_checkpoint'])==cp['experience_sha256']
  experience=torch.load(cp['experience_checkpoint'],weights_only=True,map_location='cpu')
  self.experience=DirectRouter(experience['word_index']);self.experience.load_state_dict(experience['weights'])
  context=cp['contextual'];weights=context['weights']
  self.head=VectorReadout(weights['mean'],weights['std'],context['temperature']);self.head.load_state_dict(weights)
  self.encoder=PolishVectors()
  assert self.encoder.spec['weights_sha256']==context['encoder']['weights_sha256']
  assert sha(self.encoder.spec['path']+'/model.safetensors')==self.encoder.spec['weights_sha256']
  self.eval()
  for p in self.parameters():p.requires_grad_(False)
 def tokenize(self,text):return self.parent.tokenize(text)
 def run(self,texts):
  for text in texts:self.tokenize(text)
  with torch.no_grad():
   parent=self.parent.run(texts)[0];base=parent/self.temperature
   contextual=self.head(self.encoder.contextual(texts),parent)
   experience=self.experience.run(texts)[0]/self.temperature
   logits=base+self.alpha*(contextual-base)+self.beta*(experience-base)
  return logits,None
