"""Compact rollback: retain the trained shared decoder and remove unused core one."""
from torch import nn
from joint_core import JointCoreTSI, restore_joint

class SingleDefinitionCore(JointCoreTSI):
    def checkpoint(self,template,step):
        payload=super().checkpoint(template,step)
        payload.update(format='tsi_single_definition_core_v1',core_count=1,active_core_count=1,coupling_enabled=False,joint_gradients=False)
        return payload

def compact_single(model):
    if model.coupling_enabled:raise ValueError('Cannot remove an active core')
    model.cores[0]=nn.Identity()
    model.__class__=SingleDefinitionCore
    model.joint_gradients=False
    return model.eval()

def restore_single(checkpoint):
    if checkpoint.get('format')!='tsi_single_definition_core_v1':raise ValueError('Unsupported single-core format')
    weights=dict(checkpoint['weights'])
    # The legacy constructor restores two slots. Reconstruct its temporary slot
    # from the kept core, then remove it; no first-core weights are stored.
    weights.update({'cores.0.'+k[len('cores.1.'):]:v for k,v in checkpoint['weights'].items() if k.startswith('cores.1.')})
    model=restore_joint({**checkpoint,'format':'tsi_joint_definition_core_v1','weights':weights,'coupling_enabled':False})
    return compact_single(model)
