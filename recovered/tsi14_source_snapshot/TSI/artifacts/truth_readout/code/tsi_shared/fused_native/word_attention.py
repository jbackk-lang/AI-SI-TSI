import torch
from torch import nn
from .word_language import WordInstructionBridge
class WordAttentionBridge(WordInstructionBridge):
 def __init__(self,memory):
  super().__init__(memory);self.attention_score=nn.Linear(128,1);self.attention_delta=nn.Linear(128,7);nn.init.zeros_(self.attention_score.weight);nn.init.zeros_(self.attention_score.bias);nn.init.zeros_(self.attention_delta.weight);nn.init.zeros_(self.attention_delta.bias);self.context_states={};self.arguments.register_forward_pre_hook(lambda module,inputs:self.context_states.update(sequence=inputs[0]))
 def load_native_source(self,state):
  result=self.load_state_dict(state,strict=False)
  if result.unexpected_keys or any(not k.startswith(('memory.','attention_score.','attention_delta.')) for k in result.missing_keys):raise ValueError('Invalid native source for attention growth')
 def forward(self,texts):
  operator,arguments,tokens=super().forward(texts);h=self.context_states['sequence'];score=self.attention_score(h).squeeze(-1);valid=torch.arange(h.shape[1]).unsqueeze(0)<torch.tensor([len(t) for t in tokens]).unsqueeze(-1);weights=score.masked_fill(~valid,-1e4).softmax(-1);pooled=(h*weights.unsqueeze(-1)).sum(1)
  delta=self.attention_delta(pooled);self.context_states.update(delta=delta,attention=weights,native_operator=operator)
  return operator+delta,arguments,tokens
