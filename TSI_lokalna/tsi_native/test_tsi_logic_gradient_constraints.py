import torch
from tsi_logic_gradient_constraints import project_direction
from tsi_protected_adam import ProtectedAdamUpdate

def test_multiple_boundaries_keep_free_learning_direction():
    direction=torch.tensor([1.,1.,-1.]);g=torch.tensor([[-1.,0.,0.],[0.,-1.,0.]])
    result,info=project_direction(direction,g)
    assert (g@result>=-1e-6).all()
    assert torch.allclose(result,torch.tensor([0.,0.,-1.]),atol=1e-6)
    assert info['constraints']==2

def test_optimizer_learns_without_crossing_either_boundary():
    p=torch.nn.Parameter(torch.zeros(3))
    opt=ProtectedAdamUpdate([p],rate=.01,rehearsal_weight=0.)
    opt.constraint_gradients=lambda:(torch.tensor([[-1.,0.,0.],[0.,-1.,0.]]),{})
    loss=lambda:((p-torch.tensor([-1.,-1.,1.]))**2).sum()
    event=opt.step(loss,lambda:p.sum()*0,lambda:bool((p[:2]>=-1e-7).all()))
    assert event['accepted'] and event['backtracks']==0
    assert float(p[2].detach())>0 and (p[:2]>=-1e-7).all()
    assert float(loss().detach())<3

if __name__=='__main__':
    test_multiple_boundaries_keep_free_learning_direction()
    test_optimizer_learns_without_crossing_either_boundary()
    print('2/2 multi-constraint projection checks passed')
