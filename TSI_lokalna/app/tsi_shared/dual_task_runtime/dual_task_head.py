"""Typed evidence head using both preserved TSI decoder backbones."""
import torch
from torch import nn
class DualTaskHead(nn.Module):
    def __init__(self,source):
        super().__init__();self.source=source
        for p in source.parameters():p.requires_grad_(False)
        width=source.config['width'];outwidth=source.cores[1].retained.core.config.d_model
        self.input=nn.Linear(4,width);self.query=nn.Parameter(torch.randn(width)*.02)
        self.readout=nn.Sequential(nn.Linear(2*width,outwidth),nn.GELU(),nn.LayerNorm(outwidth))
        self.reason=nn.Linear(outwidth,4)
    @property
    def matrix_schema(self):return self.source.cores[1].retained.matrix_schema
    @property
    def core(self):return self.source.cores[1].retained.core
    def train(self,mode=True):
        super().train(mode);self.source.eval();return self
    def forward(self,matrix,padding=None,trace=False):
        if matrix.ndim!=3 or matrix.shape[-1]!=4:raise ValueError('Expected B x facts x 4 typed matrix')
        b,n,_=matrix.shape
        if n>=self.source.config['context']:raise ValueError('Too many evidence rows')
        lengths=torch.full((b,),n,device=matrix.device,dtype=torch.long) if padding is None else (~padding).sum(-1)
        projected=torch.cat((self.input(matrix),self.query.expand(b,1,-1)),1)
        projected=projected.clone();projected[torch.arange(b,device=matrix.device),lengths]=self.query
        positions=torch.arange(n+1,device=matrix.device);branches=[]
        active=getattr(self,'active_cores',(1,2))
        for number,core in enumerate(self.source.cores,1):
            if number not in active:
                branches.append(projected.new_zeros(b,projected.shape[-1]))
                continue
            h=core.base.norm(core.base.blocks(projected+core.base.position(positions)))
            branches.append(h[torch.arange(b,device=matrix.device),lengths])
        h=self.readout(torch.cat(branches,-1));reason=self.reason(h)
        states=torch.stack((reason[:,0],reason[:,1],reason[:,2:].logsumexp(-1)),-1)
        return {'logits':states,'evidence_logits':reason,'h':h[:,None,:],'active_cores':list(active)}
def restore_task_head(cp):
    from joint_core import restore_joint
    model=DualTaskHead(restore_joint(cp['base_checkpoint']))
    model.load_state_dict(cp['weights'],strict=True);return model.eval()
