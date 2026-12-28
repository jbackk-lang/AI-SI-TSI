"""Training-only supervision of stop/continue; inference logits are unmodified."""
import torch
from torch.nn import functional as F

def stop_continue_loss(logits,targets,eos_id,ignore_index=-100):
    if not 0<=eos_id<logits.shape[-1]:raise ValueError('Invalid EOS identifier')
    valid=targets!=ignore_index
    if not valid.any():raise ValueError('No target tokens')
    alternatives=torch.cat((logits[...,:eos_id],logits[...,eos_id+1:]),-1)
    stop_log_odds=logits[...,eos_id]-torch.logsumexp(alternatives,-1)
    per_token=F.binary_cross_entropy_with_logits(stop_log_odds,(targets==eos_id).to(logits.dtype),reduction='none')
    return ((per_token*valid).sum(1)/valid.sum(1).clamp_min(1)).mean()
