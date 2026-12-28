"""Canonical set-valued input adapter: duplicate/order-independent typed evidence."""
import torch
from dual_task_head_v2 import DualTaskHeadV2
class DualTaskHeadV3(DualTaskHeadV2):
    def canonical(self,matrix,padding=None):
        if matrix.ndim!=3 or matrix.shape[-1]!=4:raise ValueError('Expected B x facts x 4')
        if not torch.isfinite(matrix).all() or not ((matrix==0)|(matrix==1)).all():raise ValueError('Evidence channels must be finite binary values')
        result=matrix.new_zeros(len(matrix),8,4);mask=torch.ones(len(matrix),8,dtype=torch.bool,device=matrix.device)
        for i,row in enumerate(matrix):
            valid=row.abs().sum(-1)>0
            if padding is not None:valid=valid&~padding[i]
            facts=row[valid]
            if len(facts) and not (facts[:,2:].sum(-1)==1).all():raise ValueError('Fact polarity must be exclusive')
            unique=torch.unique(facts,dim=0,sorted=True)
            if len(unique)>8:raise ValueError('Invalid typed fact channels')
            result[i,:len(unique)]=unique;mask[i,:len(unique)]=False
        return result,mask
    def forward(self,matrix,padding=None,trace=False):
        x,p=self.canonical(matrix,padding)
        return super().forward(x,p,trace)
def restore_task_head_v3(cp):
    from joint_core import restore_joint
    base={**cp['base_checkpoint'],'weights':{k[len('source.'):]:v for k,v in cp['weights'].items() if k.startswith('source.')}}
    model=DualTaskHeadV3(restore_joint(base));model.load_state_dict(cp['weights'],strict=True);return model.eval()
