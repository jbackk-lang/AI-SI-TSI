import copy,torch
from torch import nn
class LogicWorkspace(nn.Module):
 def __init__(self,source,memory_width=16):
  super().__init__();self.core=copy.deepcopy(source);self.memory_width=memory_width
  self.residual=nn.Sequential(nn.Linear(14+2*memory_width,64),nn.Tanh(),nn.Linear(64,3+memory_width))
  # Zero residual preserves the source output before any training.
  nn.init.zeros_(self.residual[-1].weight);nn.init.zeros_(self.residual[-1].bias)
 def forward(self,left,right,operator,left_memory=None,right_memory=None):
  if left_memory is None:left_memory=left.new_zeros(*left.shape[:-1],self.memory_width)
  if right_memory is None:right_memory=right.new_zeros(*right.shape[:-1],self.memory_width)
  extra=self.residual(torch.cat([left,right,self.core.operator(operator),left_memory,right_memory],-1))
  return self.core(left,right,operator)+extra[...,:3],extra[...,3:].tanh()
