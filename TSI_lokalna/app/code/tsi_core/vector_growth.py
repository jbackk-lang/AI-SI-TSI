"""Training-driven bounded growth. No test labels or inference decision rules."""
import torch,copy
from dataclasses import dataclass,asdict
from word_vector_geometry_core import WordVectorGeometryCore
@dataclass
class GrowthPolicy:
 streak:int=0
 last_new_loss:float|None=None
 max_width:int=1024
 increment:int=128
 required_windows:int=3
 def observe(self,width,new_loss,old_ratio,conflict_fraction):
  stalled=self.last_new_loss is not None and new_loss>=self.last_new_loss*.99
  pressure=old_ratio>1.05 or (conflict_fraction>=.25 and stalled)
  self.streak=self.streak+1 if pressure else 0;self.last_new_loss=new_loss
  grow=(old_ratio>=1.5 or self.streak>=self.required_windows) and width<self.max_width
  if grow:self.streak=0
  return dict(grow=grow,next_width=min(width+self.increment,self.max_width),pressure=pressure,stalled=stalled,state=asdict(self))
def transplant(dest,key,old,h,j):
 if dest.shape==old.shape:dest.copy_(old);return
 if key.startswith('expansion_context.'):
  for gate in range(3):
   dr=slice(gate*j,gate*j+h);sr=slice(gate*h,(gate+1)*h)
   if 'weight_hh' in key:dest[dr]=0;dest[dr,:h]=old[sr]
   else:dest[dr]=old[sr]
 elif key in ['vector_output.weight','expansion_operator.weight','expansion_arguments.weight']:
  dest.zero_();dest[:,:h]=old[:,:h];dest[:,j:j+h]=old[:,h:2*h]
 else:raise ValueError('Unexpected growth shape:'+key)
def grow_model(model,optimizer,param_names,width,birth_indices=None):
 h=model.expansion_width;assert h<width<=1024 and width%32==0
 new=WordVectorGeometryCore(model.memory,width);state=new.trainable_state()
 with torch.no_grad():
  for key,value in model.trainable_state().items():transplant(state[key],key,value,h,width)
 if birth_indices is not None:
  ids=torch.tensor(birth_indices,dtype=torch.long);assert len(ids)==width-h and bool(((ids>=0)&(ids<h)).all())
  original=model.trainable_state()
  with torch.no_grad():
   for suffix in ['', '_reverse']:
    for gate in range(3):
     target=slice(gate*width+h,(gate+1)*width);oldrows=gate*h+ids
     for name in ['weight_ih_l0','bias_ih_l0','bias_hh_l0']:state['expansion_context.'+name+suffix][target]=original['expansion_context.'+name+suffix][oldrows]
     key='expansion_context.weight_hh_l0'+suffix;state[key][target]=0;state[key][target,:h]=original[key][oldrows]
 new.load_trainable_state(state);params=dict(new.named_parameters())
 for name,p in params.items():p.requires_grad_(name in param_names)
 optim=torch.optim.AdamW([params[n] for n in param_names],lr=optimizer.param_groups[0]['lr'],weight_decay=0);osd=copy.deepcopy(optimizer.state_dict())
 for id_,name in zip(osd['param_groups'][0]['params'],param_names):
  for key,value in list(osd['state'][id_].items()):
   if isinstance(value,torch.Tensor) and value.ndim>0 and value.shape!=params[name].shape:
    enlarged=torch.zeros_like(params[name]);transplant(enlarged,name,value,h,width);osd['state'][id_][key]=enlarged
 optim.load_state_dict(osd)
 return new,optim
