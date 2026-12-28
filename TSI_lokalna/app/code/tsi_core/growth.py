"""Function-preserving expansion of the shared encoder and memory vectors."""
import torch
from network import TSINetwork

def expand(source,width):
 old=source.width
 if width<=old:raise ValueError('Growth width must increase')
 target=TSINetwork(width=width,max_name=source.max_name,max_facts=source.max_facts)
 with torch.no_grad():
  target.characters.weight.zero_();target.characters.weight[:,:old//2]=source.characters.weight
  for suffix in ['', '_reverse']:
   for field in ['weight_ih_l0','weight_hh_l0','bias_ih_l0','bias_hh_l0']:
    src=getattr(source.name_memory,field+suffix);dst=getattr(target.name_memory,field+suffix);dst.zero_()
    for gate in range(3):
     if src.ndim==1:dst[gate*width:gate*width+old]=src[gate*old:(gate+1)*old]
     else:
      size=old//2 if field=='weight_ih_l0' else old
      dst[gate*width:gate*width+old,:size]=src[gate*old:(gate+1)*old]
      # Zero added channels at initialization; nonzero outgoing links enable learning.
      dst[gate*width:gate*width+old,size:].normal_(0,.005)
  target.key_projection.weight.zero_();target.key_projection.bias.zero_()
  target.key_projection.weight[:old,:old]=source.key_projection.weight[:,:old]
  target.key_projection.weight[:old,width:width+old]=source.key_projection.weight[:,old:]
  target.key_projection.bias[:old]=source.key_projection.bias
  target.key_projection.weight[:,old:width].normal_(0,.005)
  target.key_projection.weight[:,width+old:].normal_(0,.005)
  target.values.weight.zero_();target.values.weight[:,:old]=source.values.weight
  target.null_value.zero_();target.null_value[:old]=source.null_value
  target.decision.weight.normal_(0,.005);target.decision.weight[:,:old]=source.decision.weight;target.decision.bias.copy_(source.decision.bias)
  target.log_scale.copy_(source.log_scale);target.null_similarity.copy_(source.null_similarity)
 return target
