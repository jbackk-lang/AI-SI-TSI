"""Two prefix encoders, learned role slots, one causal output decoder.

The first core only sees the input prefix. No candidate answer, generated token
or gold answer is supplied to it. Output vocabulary comes from one readout.
"""
import torch
from torch import nn

class PrefixRoleBridge(nn.Module):
    roles=('entity','value','current','previous')
    def __init__(self,width,inner=64,context_width=None):
        super().__init__()
        context_width=width if context_width is None else context_width
        self.key=nn.Linear(context_width,inner,bias=False)
        self.value=nn.Linear(context_width,inner,bias=False)
        self.role_queries=nn.Parameter(torch.randn(4,inner)*.02)
        self.branch=nn.Parameter(torch.zeros(2,inner))
        self.query=nn.Linear(width,inner,bias=False)
        self.output=nn.Linear(inner,width,bias=False)
        nn.init.zeros_(self.output.weight)
        self.gate=nn.Parameter(torch.tensor(-2.))
    def encode(self,first,second,mask):
        if first.shape!=second.shape:raise ValueError('Aligned prefixes required')
        keys=torch.cat([self.key(first)+self.branch[0],self.key(second)+self.branch[1]],1)
        values=torch.cat([self.value(first),self.value(second)],1)
        valid=torch.cat([mask,mask],1)
        if not valid.any(-1).all():raise ValueError('Empty input context')
        scores=torch.einsum('rd,bnd->brn',self.role_queries,keys)/keys.shape[-1]**.5
        attention=scores.masked_fill(~valid[:,None],-1e4).softmax(-1)
        return attention@values,attention
    def decode(self,h,slots):
        attention=(self.query(h)@slots.transpose(-1,-2)/slots.shape[-1]**.5).softmax(-1)
        return h+self.gate.sigmoid()*self.output(attention@slots)

