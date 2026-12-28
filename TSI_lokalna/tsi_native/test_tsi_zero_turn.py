"""Regression: repeated input symbols must not create a 1/epsilon angle gradient."""
import torch
from torch.nn import functional as F
from tsi_timdr_layers import cosine_turn

torch.manual_seed(27)
a=torch.randn(2,3,5,16,requires_grad=True)
b=torch.randn_like(a,requires_grad=True)
old=F.cosine_similarity(a,b,dim=-1,eps=1e-6)
safe=cosine_turn(a,b)
assert torch.equal(old,safe)
go=torch.autograd.grad(old.sum(),(a,b),retain_graph=True)
gs=torch.autograd.grad(safe.sum(),(a,b))
assert all(torch.equal(x,y) for x,y in zip(go,gs))

for magnitude in (0.,1e-9):
    a=torch.full((1,16),magnitude,requires_grad=True)
    b=torch.arange(1.,17.).reshape(1,16).requires_grad_()
    old=F.cosine_similarity(a,b,dim=-1,eps=1e-6)
    safe=cosine_turn(a,b)
    assert torch.equal(old,safe)
    go=torch.autograd.grad(old.sum(),(a,b),retain_graph=True)
    gs=torch.autograd.grad(safe.sum(),(a,b))
    assert go[0].norm()>1000
    assert all(torch.equal(g,torch.zeros_like(g)) for g in gs)
print('PASS: identical forward features; identical gradients for defined turns; undefined zero/near-zero turns have zero angle gradients instead of 1/epsilon spikes')
