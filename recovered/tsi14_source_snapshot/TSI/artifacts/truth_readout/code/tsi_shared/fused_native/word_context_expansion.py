import torch
from torch import nn
from .word_lexical_attention import WordLexicalAttention
class WordContextExpansion(WordLexicalAttention):
 """Source-preserving additional recurrent language capacity; frozen core unchanged."""
 def __init__(self,memory,expansion_width=128):
  super().__init__(memory)
  if not (64<=expansion_width<=1024 and expansion_width%32==0):raise ValueError('Unsupported controlled capacity width')
  self.expansion_width=expansion_width;self.expansion_context=nn.GRU(96,expansion_width,batch_first=True,bidirectional=True);self.expansion_operator=nn.Linear(2*expansion_width,7);self.expansion_arguments=nn.Linear(2*expansion_width,2)
  nn.init.zeros_(self.expansion_operator.weight);nn.init.zeros_(self.expansion_operator.bias);nn.init.zeros_(self.expansion_arguments.weight);nn.init.zeros_(self.expansion_arguments.bias)
 def load_source(self,state):
  result=self.load_state_dict(state,strict=False)
  if result.unexpected_keys or any(not n.startswith(('memory.','expansion_')) for n in result.missing_keys):raise ValueError('Invalid source state')
  # Embed the trained64 recurrent block; expanded units have no incoming influence on old-block gates initially.
  old=self.context.state_dict();new=self.expansion_context.state_dict();h=self.expansion_width
  for suffix in ['', '_reverse']:
   for gate in range(3):
    r=slice(gate*h,gate*h+64);s=slice(gate*64,(gate+1)*64)
    new['weight_ih_l0'+suffix][r]=old['weight_ih_l0'+suffix][s]
    new['weight_hh_l0'+suffix][r,:64]=old['weight_hh_l0'+suffix][s];new['weight_hh_l0'+suffix][r,64:]=0
    for kind in ['bias_ih_l0','bias_hh_l0']:new[kind+suffix][r]=old[kind+suffix][s]
  self.expansion_context.load_state_dict(new)
 def vectors(self,words):
  x=super().vectors(words);self.expansion_input=x.detach();return x
 def forward(self,texts):
  o,p,t=super().forward(texts);lengths=torch.tensor([len(x) for x in t]);x=torch.zeros(len(t),p.shape[-1],96,dtype=self.expansion_input.dtype);offset=0
  for j,ts in enumerate(t):x[j,:len(ts)]=self.expansion_input[offset:offset+len(ts)];offset+=len(ts)
  packed=nn.utils.rnn.pack_padded_sequence(x,lengths,batch_first=True,enforce_sorted=False);states,h=self.expansion_context(packed);states,_=nn.utils.rnn.pad_packed_sequence(states,batch_first=True,total_length=p.shape[-1]);self.context_states['expansion_sequence']=states
  delta_o=self.expansion_operator(torch.cat([h[-2],h[-1]],-1));delta_p=self.expansion_arguments(states).transpose(1,2).masked_fill(p<=-1e3,0)
  return o+delta_o,p+delta_p,t
