"""Learned source-copy attention, additive to the native TSI decoder."""
import torch
from torch import nn
from torch.nn import functional as F
class CopyHead(nn.Module):
 def __init__(self,width):
  super().__init__();self.query=nn.Linear(width,width,bias=False);self.key=nn.Linear(width,width,bias=False);self.gate=nn.Linear(width,1);self.width=width
  nn.init.eye_(self.query.weight);nn.init.eye_(self.key.weight);nn.init.constant_(self.gate.bias,1.)
 def forward(self,h,tokens,prefix,base_logits):
  score=self.query(h)@self.key(h).transpose(-1,-2)/(self.width**.5);positions=torch.arange(h.shape[1],device=h.device);allowed=positions[None,:]<prefix[:,None]-2;score=score.masked_fill(~allowed[:,None,:],-1e4);attention=score.softmax(-1);copy=torch.zeros_like(base_logits);copy.scatter_add_(2,torch.cat((tokens[:,1:],tokens[:,-1:]),dim=1)[:,None,:].expand(-1,h.shape[1],-1),attention);log_generate=F.logsigmoid(self.gate(h));log_copy=F.logsigmoid(-self.gate(h));return torch.logaddexp(log_generate+base_logits.log_softmax(-1),log_copy+copy.clamp_min(1e-12).log())
