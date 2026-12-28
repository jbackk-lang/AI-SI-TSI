import torch
from language import InstructionBridge
def expand_language(source,width):
 old=source.hidden_width
 if width<=old:raise ValueError('Growth must increase hidden width')
 model=InstructionBridge(width)
 with torch.no_grad():
  model.embedding.weight.copy_(source.embedding.weight)
  for suffix in ['', '_reverse']:
   for kind in ['weight_ih_l0','weight_hh_l0','bias_ih_l0','bias_hh_l0']:
    destination=getattr(model.encoder,kind+suffix);original=getattr(source.encoder,kind+suffix);destination.zero_()
    for gate in range(3):
     rows=slice(gate*width,gate*width+old);oldrows=slice(gate*old,(gate+1)*old)
     if destination.ndim==1:destination[rows].copy_(original[oldrows])
     elif kind=='weight_ih_l0':destination[rows].copy_(original[oldrows])
     else:
      destination[rows,:old].copy_(original[oldrows]);destination[rows,old:].normal_(0,.005)
  for name in ['operator','arguments']:
   dest=getattr(model,name);src=getattr(source,name);dest.weight.normal_(0,.005);dest.weight[:,:old].copy_(src.weight[:,:old]);dest.weight[:,width:width+old].copy_(src.weight[:,old:]);dest.bias.copy_(src.bias)
 return model
