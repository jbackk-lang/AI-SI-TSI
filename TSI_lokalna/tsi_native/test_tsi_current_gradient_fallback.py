"""Optimizer recovery must reduce current loss and retain exact constraints."""
import torch
from tsi_protected_adam import ProtectedAdamUpdate

def setup():
    p=torch.nn.Parameter(torch.tensor([0.,0.]))
    opt=ProtectedAdamUpdate([p],rate=.1,rehearsal_weight=0.,max_backtracks=4)
    # Deliberately stale momentum opposes learning the newly requested target.
    opt.first=torch.tensor([10.,0.]);opt.second=torch.ones(2);opt.steps=10
    opt.current_gradient_fallback=True
    return p,opt

def test_stale_momentum_recovers_without_changing_protected_coordinate():
    p,opt=setup()
    old=lambda:p[1].square()
    new=lambda:(p[0]-1).square()
    event=opt.step(new,old,lambda:bool(p[1]==0))
    assert event['accepted'] and event['direction_mode']=='current_full_gradient'
    assert 0<float(p[0].detach())<1 and float(p[1].detach())==0
    assert float(new().detach())<1 and opt.steps==11

def test_rejected_fallback_restores_weights_and_moments():
    p,opt=setup()
    before=p.detach().clone();first=opt.first.clone();second=opt.second.clone()
    event=opt.step(lambda:(p[0]-1).square(),lambda:p[1].square(),lambda:False)
    assert not event['accepted']
    assert torch.equal(p,before) and torch.equal(opt.first,first)
    assert torch.equal(opt.second,second) and opt.steps==10

if __name__=='__main__':
    test_stale_momentum_recovers_without_changing_protected_coordinate()
    test_rejected_fallback_restores_weights_and_moments()
    print('2/2 optimizer recovery checks passed')
