import torch
from torch import nn
from word_lexical_attention import WordLexicalAttention
class WordLocalArgumentResidual(WordLexicalAttention):
 """Shared learned token salience for both argument slots; no slot-specific name bias."""
 def __init__(self,memory):
  super().__init__(memory);self.local_argument_score=nn.Linear(96,1,bias=False);nn.init.zeros_(self.local_argument_score.weight)
 def vectors(self,words):
  features=super().vectors(words);self.local_argument_features=features;return features
 def load_lexical_source(self,state):
  result=self.load_state_dict(state,strict=False)
  if result.unexpected_keys or any(not k.startswith(('memory.','local_argument_score.')) for k in result.missing_keys):raise ValueError('Invalid local argument source')
 def forward(self,texts):
  op,args,tokens=super().forward(texts);flat=self.local_argument_score(self.local_argument_features).squeeze(-1);scores=torch.zeros_like(args[:,0,:]);offset=0
  for i,t in enumerate(tokens):scores[i,:len(t)]=flat[offset:offset+len(t)];offset+=len(t)
  delta=scores[:,None,:].expand_as(args).masked_fill(args<=-1e3,0)
  return op,args+delta,tokens
