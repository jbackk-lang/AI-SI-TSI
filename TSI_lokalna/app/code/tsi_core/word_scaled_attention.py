import torch
from word_attention import WordAttentionBridge
class WordScaledAttention(WordAttentionBridge):
 def __init__(self,memory):
  super().__init__(memory);self.log_branch_scale=torch.nn.Parameter(torch.zeros(()))
 def load_attention_source(self,state):
  result=self.load_state_dict(state,strict=False)
  if result.unexpected_keys or any(not (k.startswith('memory.') or k=='log_branch_scale') for k in result.missing_keys):raise ValueError('Invalid source for branch calibration')
 def forward(self,texts):
  operator,arguments,tokens=super().forward(texts);scale=self.log_branch_scale.exp().clamp(.05,20)
  return self.context_states['native_operator']+scale*self.context_states['delta'],arguments,tokens
