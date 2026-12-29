"""Two preserved cores with a trainable internal, causal activation bridge."""
import math, weakref
import torch
from torch import nn
from dual_core import DualCoreTSI, restore_dual

class SynchronizedDualTSI(DualCoreTSI):
    def __init__(self, checkpoint, initial_strength=.10):
        nn.Module.__init__(self)
        restored=restore_dual(checkpoint)
        self.cores=restored.cores;self.router=restored.router
        self._tokenizer=restored._tokenizer;self.config=restored.config
        self.coupling_enabled=True
        self.joint_gradients=False
        self.sync_logit=nn.Parameter(torch.tensor(math.log(initial_strength/(1-initial_strength))))
        original=self.cores[1].represent
        owner=weakref.ref(self)
        def coupled(tokens,prefixes,groups):
            module=owner();logits,second=original(tokens,prefixes,groups)
            if not module.coupling_enabled:return logits,second
            if module.joint_gradients:
                _,first=module.cores[0].represent(tokens,prefixes,groups)
            else:
                with torch.no_grad():_,first=module.cores[0].represent(tokens,prefixes,groups)
            alpha=module.sync_logit.sigmoid()
            fused=(1-alpha)*second+alpha*(first if module.joint_gradients else first.detach())
            return module.cores[1].base.output(fused),fused
        self.cores[1].represent=coupled

    def checkpoint(self, template, step):
        payload=super().checkpoint(template,step)
        payload.update(format='tsi_synchronized_dual_v1',coupling='causal first-to-second hidden state convex mixture',initial_strength=.10,coupling_enabled=self.coupling_enabled)
        return payload

def restore_synchronized(checkpoint):
    if checkpoint.get('format')!='tsi_synchronized_dual_v1':raise ValueError('Unsupported synchronized format')
    plain={**checkpoint,'format':'tsi_dual_core_v1','weights':{k:v for k,v in checkpoint['weights'].items() if k!='sync_logit'}}
    model=SynchronizedDualTSI(plain,checkpoint.get('initial_strength',.10))
    model.load_state_dict(checkpoint['weights'],strict=True)
    model.coupling_enabled=checkpoint.get('coupling_enabled',True)
    return model.eval()
