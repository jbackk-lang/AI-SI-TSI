"""PyTorch adaptation of KHIPU-NEURAL ae2bb87; no NumPy runtime dependency.

Original: Copyright (c) 2026 Jacek Stanisław Kielich, all rights reserved.
Local adaptation for TSI at the repository owner's request. Not a causal solver.
"""
import math
import torch
from torch import nn
from torch.nn import functional as F

def balanced_codes(t):
    if t.ndim<1 or t.shape[-1]<1 or not torch.isfinite(t).all():
        raise ValueError('Expected finite nonempty axis vectors')
    hard=torch.where(t>=0,torch.ones_like(t),-torch.ones_like(t))
    shape=hard.shape;axes=shape[-1];q=hard.reshape(-1,axes).clone();soft=t.detach().reshape(-1,axes)
    for _ in range(axes//2+1):
        total=q.sum(-1);fix=total.abs()>1
        if not fix.any():break
        majority=total.sign()
        candidates=soft.abs().masked_fill(q!=majority[:,None],float('inf'))
        # argmin chooses the first index at ties, matching the NumPy reference.
        idx=candidates.argmin(-1);rows=fix.nonzero(as_tuple=True)[0]
        q[rows,idx[rows]]=-majority[rows]
    return q.reshape(shape)

class StateBottleneck(nn.Module):
    def __init__(self,d_in,n_axes=9,quantized=True):
        super().__init__()
        if d_in<1 or n_axes<1:raise ValueError('Positive dimensions required')
        self.d_in=d_in;self.n_axes=n_axes;self.quantized=quantized
        self.Wq=nn.Parameter(torch.randn(n_axes,d_in)/math.sqrt(d_in));self.bq=nn.Parameter(torch.zeros(n_axes))

    def forward(self,x):
        if x.shape[-1]!=self.d_in or not torch.isfinite(x).all():raise ValueError('Invalid bottleneck input')
        t=torch.tanh(F.linear(x,self.Wq,self.bq))
        if not self.quantized:return t
        q=balanced_codes(t.detach())
        return q+(t-t.detach())  # Hard forward, declared STE backward through tanh.

class KhipuPairwise(nn.Module):
    """Adjacent category-pair aggregation, not factual or causal validity."""
    def __init__(self,d_in=8,n_axes=9,hidden=16,quantized=True):
        super().__init__();self.bottleneck=StateBottleneck(d_in,n_axes,quantized)
        self.W1=nn.Parameter(torch.randn(hidden,2*n_axes)/math.sqrt(2*n_axes));self.b1=nn.Parameter(torch.zeros(hidden))
        self.w2=nn.Parameter(torch.randn(hidden)/math.sqrt(hidden));self.b2=nn.Parameter(torch.zeros(1))

    def forward(self,x,present=None):
        if x.ndim!=3 or x.shape[1]<1:raise ValueError('Expected [batch,time,features]')
        if present is None:present=torch.ones(x.shape[:2],dtype=torch.bool,device=x.device)
        if present.shape!=x.shape[:2] or present.dtype!=torch.bool:raise ValueError('Invalid evidence presence mask')
        # Missing data must not acquire a valid category through quantization.
        x=x.masked_fill(~present.unsqueeze(-1),0)
        q=self.bottleneck(x);pairs=torch.cat([q[:,:-1],q[:,1:]],-1)
        h=torch.tanh(F.linear(pairs,self.W1,self.b1))
        scores=F.linear(h,self.w2.unsqueeze(0),self.b2).squeeze(-1)
        valid=present[:,:-1]&present[:,1:]
        return scores.masked_fill(~valid,0).sum(-1)

    def load_numpy_reference(self,parameters):
        with torch.no_grad():
            for name,value in parameters.items():
                target=getattr(self.bottleneck,name) if name in ('Wq','bq') else getattr(self,name)
                tensor=torch.as_tensor(value,dtype=target.dtype,device=target.device)
                if tensor.shape!=target.shape:raise ValueError('Parameter shape mismatch: '+name)
                target.copy_(tensor)

class PairwiseBaseline(nn.Module):
    def __init__(self,d_in=8,hidden=22):
        super().__init__();self.net=nn.Sequential(nn.Linear(2*d_in,hidden),nn.Tanh(),nn.Linear(hidden,1))
    def forward(self,x):return self.net(torch.cat([x[:,:-1],x[:,1:]],-1)).squeeze(-1).sum(-1)
