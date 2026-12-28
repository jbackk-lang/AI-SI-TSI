"""Cap auxiliary rehearsal gradients relative to the lesson being learned."""
import torch


def bounded_replay_weight(primary_loss, replay_loss, parameters, requested=.5, max_ratio=.25):
    if requested < 0 or not 0 <= max_ratio <= 1:
        raise ValueError('Invalid rehearsal budget')
    parameters=list(parameters)
    norms=[]
    for objective in (primary_loss,replay_loss):
        grads=torch.autograd.grad(objective,parameters,allow_unused=True)
        squared=sum(g.detach().square().sum() for g in grads if g is not None)
        norm=float(torch.sqrt(squared))
        if not torch.isfinite(torch.tensor(norm)):
            raise ValueError('Nonfinite objective gradient')
        norms.append(norm)
    primary_norm,replay_norm=norms
    scale=min(requested,max_ratio*primary_norm/max(replay_norm,1e-16))
    return scale,dict(primary_gradient_norm=primary_norm,replay_gradient_norm=replay_norm,
                      replay_weight=scale,max_ratio=max_ratio,
                      weighted_replay_gradient_norm=scale*replay_norm)
