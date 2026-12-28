"""One canonical, unique T/F/U label mapping for auxiliary neural training."""
import torch
from torch.nn import functional as F

STATES = ('T', 'F', 'U')


def state_loss(logits, tokenizer, value):
    if value not in STATES:
        raise ValueError('Unknown logical state')
    encoded = [tokenizer.encode(state).ids for state in STATES]
    if any(len(ids) != 1 for ids in encoded):
        raise ValueError('Logical states must each have one token')
    ids = [row[0] for row in encoded]
    if len(set(ids)) != 3:
        raise ValueError('Logical state token IDs must be distinct')
    index = torch.tensor(ids, device=logits.device)
    target = torch.tensor([STATES.index(value)], device=logits.device)
    return F.cross_entropy(logits.index_select(-1, index).reshape(1, 3), target)
