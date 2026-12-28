import torch
from tsi_rehearsal_balance import bounded_replay_weight


def test_auxiliary_budget_keeps_primary_gradient():
    p=torch.nn.Parameter(torch.tensor([0.,0.]))
    scale,detail=bounded_replay_weight((p[0]-1).square(),100*(p[1]-1).square(),[p])
    assert abs(scale-.0025)<1e-9
    assert detail['weighted_replay_gradient_norm']<=.25*detail['primary_gradient_norm']+1e-8
    objective=(p[0]-1).square()+scale*100*(p[1]-1).square()
    g=torch.autograd.grad(objective,[p])[0]
    assert torch.allclose(g,torch.tensor([-2.,-.5]))
    assert torch.equal(p.detach(),torch.zeros(2))


if __name__=='__main__':
    test_auxiliary_budget_keeps_primary_gradient()
    print('Auxiliary gradient budget passed; primary gradient retained, weights unchanged')
