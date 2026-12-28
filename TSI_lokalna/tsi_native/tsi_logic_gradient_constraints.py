"""Protect multiple endangered logic margins instead of one changing worst case."""
import torch

def project_direction(direction,gradients):
    if gradients.ndim!=2 or gradients.shape[1]!=direction.numel():raise ValueError('Invalid constraint gradient matrix')
    if not torch.isfinite(gradients).all():raise ValueError('Nonfinite constraint gradient')
    norms=gradients.norm(dim=1);g=gradients[norms>1e-12]
    if not len(g):return direction,dict(constraints=0,minimum_dot=None)
    g=g/g.norm(dim=1,keepdim=True)
    dots=g@direction
    gram=(g@g.T).double();b=dots.double()
    lipschitz=torch.linalg.eigvalsh(gram).max().clamp_min(1e-12)
    dual=torch.zeros_like(b)
    for _ in range(200):dual=(dual-(gram@dual+b)/lipschitz).clamp_min(0)
    result=direction+dual.to(direction.dtype)@g
    # Correct small numerical/optimization residuals in the explicit halfspaces.
    for _ in range(40):
        remaining=g@result;index=int(remaining.argmin())
        if float(remaining[index])>=-1e-6:break
        result=result-remaining[index]*g[index]
    remaining=g@result
    return result,dict(constraints=len(g),minimum_dot_before=float(dots.min()),
                       minimum_dot=float(remaining.min()),
                       relative_direction_change=float((result-direction).norm()/direction.norm().clamp_min(1e-12)))

def active_logic_gradients(model,batch,threshold=1.):
    source,prefix,target=batch
    logits=model(source,prefix);valid=target!=-100
    gold=logits.gather(-1,target.clamp_min(0)[...,None]).squeeze(-1)
    other=logits.clone();other.scatter_(-1,target.clamp_min(0)[...,None],-torch.inf)
    margins=gold-other.amax(-1)
    indices=((margins<threshold)&valid).nonzero().tolist()
    params=list(model.parameters());rows=[]
    for i,(row,column) in enumerate(indices):
        gradient=torch.autograd.grad(-margins[row,column],params,allow_unused=True,
                                     retain_graph=i+1<len(indices))
        rows.append(torch.cat([(torch.zeros_like(p) if g is None else g).reshape(-1) for p,g in zip(params,gradient)]))
    matrix=torch.stack(rows) if rows else logits.new_empty((0,sum(p.numel() for p in params)))
    return matrix,dict(positions=indices,margin_threshold=threshold,
                       minimum_margin=float(margins[valid].detach().min()))
