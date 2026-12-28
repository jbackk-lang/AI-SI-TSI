"""Trainable T/F/U conditioning inside the native cross-attention memory path.

The packed word supplies role statuses, never an answer. Projection starts at
zero to preserve the parent generator exactly. All text is generated normally.
"""
import torch
from torch import nn
from cross_attention_decoder import CrossAttentionDecoder
from ternary_memory_word import FIELDS,unpack

class TernaryMemoryDecoder(CrossAttentionDecoder):
 def __init__(self,context_width=192,**config):
  super().__init__(context_width=context_width,**config)
  self.truth_projection=nn.Linear(12,context_width,bias=False)
  nn.init.zeros_(self.truth_projection.weight)
 def condition_memory(self,memory,word,source_groups,padding):
  row=unpack(word)
  vector=memory.new_zeros(1,12)
  for index,field in enumerate(FIELDS):vector[0,3*index+('T','F','U').index(getattr(row,field))]=1
  mask=torch.cat([source_groups==2,source_groups==2],dim=1)&~padding
  if not mask.any():raise ValueError('A truth word needs an explicit S2 memory source')
  if mask.shape!=memory.shape[:2]:raise ValueError('Memory role mask shape mismatch')
  return memory+mask[:,:,None]*self.truth_projection(vector)[:,None,:]

def restore_ternary(raw):
 from research_model_runtime import _restore_raw
 if raw.get('format')!='tsi_ternary_memory_direct_v1':raise ValueError('Unknown ternary checkpoint')
 parent=dict(raw);parent['format']='tsi_end_to_end_direct_v1'
 parent['generator_weights']={k:v for k,v in raw['generator_weights'].items() if k!='truth_projection.weight'}
 runtime,guard=_restore_raw(parent)
 decoder=TernaryMemoryDecoder(context_width=raw['cross_attention_context_width'],**raw['generator_config'])
 decoder.load_state_dict(raw['generator_weights'],strict=True);runtime.decoder=decoder.eval()
 return runtime,guard
