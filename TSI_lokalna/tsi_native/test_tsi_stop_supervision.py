import torch
from tsi_stop_supervision import stop_continue_loss
torch.set_num_threads(1)
logits=torch.zeros((1,4,8),requires_grad=True)
with torch.no_grad():logits[...,2]=8.
targets=torch.tensor([[4,5,2,-100]])
before=logits.detach().clone();loss=stop_continue_loss(logits,targets,2);loss.backward()
assert logits.grad[0,0,2]>0 and logits.grad[0,1,2]>0
assert logits.grad[0,2,2]<0 and logits.grad[0,3].abs().sum()==0
assert torch.equal(logits.detach(),before),'Training objective rewrote logits'
print('PASS: premature stopping gets downward gradient, true end gets upward gradient, padding ignored, inference logits unchanged.')
