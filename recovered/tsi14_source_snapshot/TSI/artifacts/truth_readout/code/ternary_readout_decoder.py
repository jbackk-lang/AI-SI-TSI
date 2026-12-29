"""Native learned conditional readout for explicit F/U memory-role statuses.

Confirmed T input and absent status preserve the parent path exactly. F/U adds
a learned hidden-state-dependent logit correction; no answer text is stored in
the runtime. The head is trained before any joint unfreezing is attempted.
"""
import torch
from torch import nn
from ternary_memory_decoder import TernaryMemoryDecoder,restore_ternary
from ternary_memory_word import unpack,FIELDS

class TernaryReadoutDecoder(TernaryMemoryDecoder):
 readout_uses_memory_word=True
 def __init__(self,context_width=192,status_width=128,**config):
  super().__init__(context_width=context_width,**config)
  self.status_width=status_width
  self.status_hidden=nn.Linear(self.config['width']+12,status_width)
  self.status_output=nn.Linear(status_width,self.config['vocab'])
  nn.init.zeros_(self.status_output.weight);nn.init.zeros_(self.status_output.bias)
 def role_features(self,word,reference):
  row=unpack(word);vector=reference.new_zeros(12)
  for i,field in enumerate(FIELDS):vector[3*i+('T','F','U').index(getattr(row,field))]=1
  return vector
 def status_logits(self,h,features):
  return self.status_output(torch.nn.functional.gelu(self.status_hidden(torch.cat([h,features],dim=-1))))
 def forward(self,x,memory=None,padding=None,memory_word=None):
  h=self.encode(x,memory,padding);base=self.output(h)
  if memory_word is None:return base
  row=unpack(memory_word)
  if all(getattr(row,field)=='T' for field in FIELDS):return base
  features=self.role_features(memory_word,h).view(1,1,12).expand(h.shape[0],h.shape[1],12)
  return base+self.status_logits(h,features)

def restore_readout(raw):
 if raw.get('format')!='tsi_ternary_readout_direct_v1':raise ValueError('Unknown readout checkpoint')
 parent=dict(raw);parent['format']='tsi_ternary_memory_direct_v1'
 parent['generator_weights']={k:v for k,v in raw['generator_weights'].items() if not k.startswith(('status_hidden.','status_output.'))}
 runtime,guard=restore_ternary(parent)
 decoder=TernaryReadoutDecoder(context_width=raw['cross_attention_context_width'],status_width=raw['status_width'],**raw['generator_config'])
 decoder.load_state_dict(raw['generator_weights'],strict=True);runtime.decoder=decoder.eval()
 return runtime,guard
