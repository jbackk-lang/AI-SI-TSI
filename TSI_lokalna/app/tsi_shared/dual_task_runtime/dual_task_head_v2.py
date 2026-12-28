"""Permutation-invariant matrix adapter plus both preserved native backbones."""
import torch
from torch import nn
from dual_task_head import DualTaskHead
class DualTaskHeadV2(DualTaskHead):
    def __init__(self,source):
        super().__init__(source)
        outwidth=source.cores[1].retained.core.config.d_model
        self.rows=nn.Sequential(nn.Linear(4,64),nn.GELU(),nn.Linear(64,64),nn.GELU())
        self.pool=nn.Sequential(nn.Linear(64,outwidth),nn.GELU(),nn.Linear(outwidth,outwidth))
    def forward(self,matrix,padding=None,trace=False):
        valid=matrix.abs().sum(-1)>0
        if padding is not None:valid=valid&~padding
        # Canonical order is a representation convention, not a truth rule.
        key=matrix@matrix.new_tensor([8.,4.,2.,1.]);key=key.masked_fill(~valid,-1)
        order=key.argsort(-1,descending=True)
        ordered=matrix.gather(1,order[:,:,None].expand(-1,-1,4));mask=~valid.gather(1,order)
        base=super().forward(ordered,mask,trace)
        local=(self.rows(matrix)*valid[:,:,None]).sum(1)
        h=base['h'][:,0]+self.pool(local)
        reason=self.reason(h)
        return {'logits':torch.stack((reason[:,0],reason[:,1],reason[:,2:].logsumexp(-1)),-1),'evidence_logits':reason,'h':h[:,None,:],'active_cores':base['active_cores']}
def restore_task_head_v2(cp):
    from joint_core import restore_joint
    model=DualTaskHeadV2(restore_joint(cp['base_checkpoint']));model.load_state_dict(cp['weights'],strict=True);return model.eval()
