"""Reusable full-network update with rehearsal-gradient projection and backtracking."""
import math
import torch

class ProtectedNeuralUpdate:
    def __init__(self,parameters,rate=.005,rehearsal_weight=.2,max_backtracks=10):
        self.params=list(parameters)
        if not self.params or not all(p.requires_grad for p in self.params):raise ValueError('All supplied neural weights must be trainable')
        if not math.isfinite(rate) or rate<=0 or rehearsal_weight<0 or max_backtracks<1:raise ValueError('Invalid update settings')
        self.rate=rate;self.rehearsal_weight=rehearsal_weight;self.max_backtracks=max_backtracks

    def _gradient(self,loss):
        grads=torch.autograd.grad(loss,self.params,allow_unused=True)
        return torch.cat([(torch.zeros_like(p) if g is None else g).reshape(-1) for p,g in zip(self.params,grads)])

    def _assign(self,vector):
        with torch.no_grad():
            offset=0
            for p in self.params:
                n=p.numel();p.copy_(vector[offset:offset+n].view_as(p));offset+=n

    def step(self,new_loss,old_loss,old_predictions_preserved):
        """Callbacks compute differentiable losses and an inference-only old-lesson check."""
        before=torch.cat([p.detach().reshape(-1) for p in self.params]).clone()
        go=self._gradient(old_loss())
        loss=new_loss();initial=float(loss.detach());gn=self._gradient(loss)
        dot=float(gn@go);norm=float(go@go)
        projected=dot<0 and norm>1e-16
        if projected:gn=gn-(dot/norm)*go
        direction=gn+self.rehearsal_weight*go
        direction=direction/direction.norm().clamp_min(1.)
        if not torch.isfinite(direction).all():raise ValueError('Nonfinite update rejected')
        rate=self.rate
        for attempt in range(self.max_backtracks):
            self._assign(before-rate*direction)
            with torch.no_grad():
                after=float(new_loss());preserved=bool(old_predictions_preserved())
            if preserved and after<=initial+1e-6:
                return dict(accepted=True,projected=projected,gradient_dot=dot,
                    learning_rate=rate,backtracks=attempt,new_loss_before=initial,new_loss_after=after)
            rate*=.5
        self._assign(before)
        return dict(accepted=False,projected=projected,gradient_dot=dot,
            learning_rate=0.,backtracks=self.max_backtracks,new_loss_before=initial,new_loss_after=initial)
