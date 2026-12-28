"""Per-example worst-token loss: easy continuations cannot dilute early errors."""
import torch

def hard_token_loss(selected_log_probabilities,valid,k=4):
    if k<1:raise ValueError('k must be positive')
    values=[]
    for selected,mask in zip(selected_log_probabilities,valid):
        losses=-selected[mask]
        if not losses.numel():raise ValueError('Empty target')
        values.append(losses.topk(min(k,losses.numel())).values.mean())
    if not values:raise ValueError('Empty batch')
    return torch.stack(values).mean()
