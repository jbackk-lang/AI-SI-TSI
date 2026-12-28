import torch
from torch import nn
from .word_context_expansion import WordContextExpansion
class WordVectorGeometryCore(WordContextExpansion):
 """Additional context learns numeric vector operations; SOURCE text function remains preserved."""
 def __init__(self,memory,expansion_width=128):
  super().__init__(memory,expansion_width)
  self.vector_output=nn.Linear(2*expansion_width,96)
  nn.init.zeros_(self.vector_output.weight);nn.init.zeros_(self.vector_output.bias)
 def load_expanded_source(self,state):
  result=self.load_state_dict(state,strict=False)
  if result.unexpected_keys or any(not n.startswith(('memory.','vector_output.')) for n in result.missing_keys):raise ValueError('Invalid vector core source')
 def operate_vectors(self,operation_vector,left,right):
  if operation_vector.shape!=left.shape or left.shape!=right.shape or left.ndim!=2 or left.shape[-1]!=96:raise ValueError('Expected equal Bx96 vectors')
  if not all(torch.isfinite(x).all() for x in [operation_vector,left,right]):raise ValueError('Nonfinite vector input')
  sequence=torch.stack([operation_vector,left,right],dim=1)
  _,h=self.expansion_context(sequence)
  return self.vector_output(torch.cat([h[-2],h[-1]],dim=-1))
