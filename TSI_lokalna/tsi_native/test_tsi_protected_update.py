import torch
from tsi_protected_update import ProtectedNeuralUpdate
torch.set_num_threads(1)
p=torch.nn.Parameter(torch.tensor([0.,0.]))
update=ProtectedNeuralUpdate([p],rate=.01)
old=lambda:(p[0]+1).square()
new=lambda:(p[0]-1).square()+(p[1]-1).square()
result=update.step(new,old,lambda:p[0]<=0)
assert result['projected'] and result['accepted'] and p[0]<0 and p[1]>0
assert result['new_loss_after']<result['new_loss_before']
before=p.detach().clone()
result=update.step(new,old,lambda:False)
assert not result['accepted'] and torch.equal(p.detach(),before)
print('PASS: conflicting update projected; new loss improves while old condition holds; failed acceptance restores all weights exactly.')
