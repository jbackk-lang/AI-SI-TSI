import torch
from torch import nn
from word_lexical_attention import WordLexicalAttention
from word_language import WordInstructionBridge
class WordLexicalScaled(WordLexicalAttention):
 def __init__(self,memory):
  super().__init__(memory);self.log_feature_scale=nn.Parameter(torch.zeros(()))
 def load_source(self,state):
  r=self.load_state_dict(state,strict=False)
  if r.unexpected_keys or any(not(k.startswith('memory.') or k=='log_feature_scale') for k in r.missing_keys):raise ValueError('Invalid scaled lexical source')
 def vectors(self,words):
  value=super().vectors(words);base=WordInstructionBridge.vectors(self,words)
  return base+self.log_feature_scale.exp().clamp(.05,8)*(value-base)
