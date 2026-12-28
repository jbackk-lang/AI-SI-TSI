"""Padding, token/sequence weighting and gradients for the revised loss."""
import torch
from evidence_generator import EvidenceGenerator

class Fixture:
    def __init__(self):
        self.logits=torch.tensor([[2.,0.,-1.],[-2.,0.,2.]],requires_grad=True)
    def step(self,previous,state,memory):
        return self.logits.log_softmax(-1),state,None

fixture=Fixture()
targets=torch.tensor([[0,-100,-100],[1,2,2]])
memory={'state':torch.zeros(2,1)}
lp=fixture.logits.log_softmax(-1)
token=EvidenceGenerator.teacher_force(fixture,memory,targets,0)
sequence=EvidenceGenerator.teacher_force(fixture,memory,targets,0,sequence_mean=True)
assert torch.allclose(token,(-lp[0,0]-lp[1,1]-2*lp[1,2])/4)
assert torch.allclose(sequence,(-lp[0,0]+(-lp[1,1]-2*lp[1,2])/3)/2)
sequence.backward()
assert torch.isfinite(fixture.logits.grad).all() and (fixture.logits.grad.abs().sum(1)>0).all()
print('PASS: default token weighting preserved; balanced per-answer weighting and padding gradients correct.')
