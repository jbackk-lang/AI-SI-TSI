import torch
from torch import nn
from word_lexical_attention import WordLexicalAttention
class WordEndpointReadout(WordLexicalAttention):
 """Learned soft forward-state readout, no supplied boundary at inference."""
 def __init__(self,memory):
  super().__init__(memory)
  self.endpoint_score=nn.Linear(64,1)
  self.endpoint_mix=nn.Parameter(torch.zeros(()))
  self.operator.register_forward_pre_hook(lambda module,inputs:self.context_states.update(native_input=inputs[0]))
 def load_lexical_source(self,state):
  result=self.load_state_dict(state,strict=False)
  if result.unexpected_keys or any(not k.startswith(('memory.','endpoint_')) for k in result.missing_keys):raise ValueError('Invalid lexical source')
 def forward(self,texts):
  op,args,tokens=super().forward(texts);h=self.context_states['sequence'];valid=torch.arange(h.shape[1])[None,:]<torch.tensor([len(t) for t in tokens])[:,None]
  score=self.endpoint_score(h[:,:,:64]).squeeze(-1);weights=score.masked_fill(~valid,-1e4).softmax(-1)
  pooled=(weights[:,:,None]*h[:,:,:64]).sum(1)
  delta=torch.nn.functional.linear(pooled-self.context_states['native_input'][:,:64],self.operator.weight[:,:64])
  self.context_states.update(endpoint_weights=weights,endpoint_delta=delta)
  return op+self.endpoint_mix.tanh()*delta,args,tokens
