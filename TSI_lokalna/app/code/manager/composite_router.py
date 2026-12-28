import torch
from full_coverage import sha
from learned_ensemble import LearnedEnsemble
from pretrained_residual_router import PretrainedResidualRouter

class CompositeRouter(torch.nn.Module):
 def __init__(self,cp):
  super().__init__();assert cp['kind']=='CompositeResidualIntent'
  source=cp['source_manager'];assert source['model_kind']=='learned_ensemble' and sha(source['checkpoint'])==source['sha256']
  self.ensemble=LearnedEnsemble(torch.load(source['checkpoint'],weights_only=True,map_location='cpu'))
  self.native=PretrainedResidualRouter(cp['native']);self.gamma=cp['gamma']
  assert cp['native']['encoder']['weights_sha256']==self.ensemble.encoder.spec['weights_sha256']
  # Both models use exactly the same frozen embeddings and lower10 layers.
  frozen=self.ensemble.encoder.model;adapted=self.native.adapted.base_model
  adapted.embeddings=frozen.embeddings
  for i in range(10):adapted.encoder.layer[i]=frozen.encoder.layer[i]
  self.eval()
  for p in self.parameters():p.requires_grad_(False)
 def tokenize(self,text):return self.ensemble.tokenize(text)
 def run(self,texts):
  for text in texts:self.tokenize(text)
  parts=[]
  with torch.no_grad():
   for start in range(0,len(texts),16):
    batch=texts[start:start+16];original=self.ensemble.run(batch)[0]
    inputs=self.native.tokenizer(batch,padding=True,truncation=True,max_length=192,return_tensors='pt')
    parts.append(original+self.gamma*self.native.adapted(**inputs).logits)
  return torch.cat(parts),None
