"""Keep known output distributions while learning a new reading task."""
import torch
from torch.nn import functional as F


def token_anchor(student_logp,teacher_logp,mask,temperature=2.):
    if student_logp.shape!=teacher_logp.shape or mask.shape!=student_logp.shape[:2] or not mask.any():
        raise ValueError('Invalid token retention targets')
    teacher=F.softmax(teacher_logp.detach()/temperature,dim=-1)
    divergence=F.kl_div(F.log_softmax(student_logp/temperature,dim=-1),teacher,reduction='none').sum(-1)
    return divergence[mask].mean().clamp_min(0)*temperature**2


def source_anchor(student,teacher):
    return F.kl_div(student.clamp_min(1e-12).log(),teacher.detach(),reduction='none').sum(-1).mean().clamp_min(0)
