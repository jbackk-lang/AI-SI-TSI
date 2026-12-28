import torch
from torch import nn
from .network import VOCAB
from .word_attention import WordAttentionBridge
class WordLexicalAttention(WordAttentionBridge):
 """Task-language residual features; frozen fact encoder and retrieval unchanged."""
 def __init__(self,memory):
  super().__init__(memory)
  self.lexical_characters=nn.Embedding(len(VOCAB)+1,16,padding_idx=0)
  self.lexical_encoder=nn.GRU(16,16,batch_first=True,bidirectional=True)
  self.lexical_projection=nn.Linear(32,96)
  nn.init.zeros_(self.lexical_projection.weight);nn.init.zeros_(self.lexical_projection.bias)
 def load_attention_source(self,state):
  result=self.load_state_dict(state,strict=False)
  if result.unexpected_keys or any(not(k.startswith('memory.') or k.startswith('lexical_')) for k in result.missing_keys):raise ValueError('Invalid lexical source')
 def vectors(self,words):
  base=super().vectors(words)
  unique=list(dict.fromkeys(words));lengths=torch.tensor([len(w) for w in unique]);tokens=torch.zeros(len(unique),int(lengths.max()),dtype=torch.long)
  for j,w in enumerate(unique):tokens[j,:len(w)]=torch.tensor([VOCAB[c] for c in w])
  packed=nn.utils.rnn.pack_padded_sequence(self.lexical_characters(tokens),lengths,batch_first=True,enforce_sorted=False)
  _,h=self.lexical_encoder(packed);residual=self.lexical_projection(torch.cat([h[-2],h[-1]],-1))
  lookup={w:j for j,w in enumerate(unique)}
  return base+residual[torch.tensor([lookup[w] for w in words])]
