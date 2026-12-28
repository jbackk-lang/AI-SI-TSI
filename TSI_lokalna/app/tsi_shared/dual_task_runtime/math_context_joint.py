"""Train mathematical input representations as well as mathematical readout."""
import torch
from torch import nn
from native_generator import Block
from math_student_joint import MathStudentJoint,restore_math_student

class MathContextJoint(MathStudentJoint):
    def contextualize(self,first,second,tokens,return_latents=False):
        outputs=[];latents=[]
        for i,core in enumerate(self.cores):
            positions=torch.arange(tokens.shape[1],device=tokens.device)
            embedded=core.base.embedding(tokens)+core.base.position(positions)
            latent=self.math_input_encoders[i](embedded)
            latents.append(latent);outputs.append((first if i==0 else second)+self.math_input_projections[i](latent))
        return (outputs,latents) if return_latents else outputs
    def math_features(self,tokens,prefixes,groups):
        first,second=MathStudentJoint.math_features(self,tokens,prefixes,groups)
        return self.contextualize(first,second,tokens)
    def checkpoint(self,template,step):
        cp=super().checkpoint(template,step);cp['format']='tsi_math_context_joint_v1';return cp

def extend_math_context(model):
    model.__class__=MathContextJoint;width=model.cores[1].width
    model.math_input_encoders=nn.ModuleList([nn.Sequential(nn.Linear(width,128),Block(128,4),Block(128,4),nn.LayerNorm(128)) for _ in range(2)])
    model.math_input_projections=nn.ModuleList([nn.Linear(128,width) for _ in range(2)])
    model.math_role_heads=nn.ModuleList([nn.Linear(128,8) for _ in range(2)])
    for p in model.math_input_projections:nn.init.zeros_(p.weight);nn.init.zeros_(p.bias)
    return model.eval()

def restore_math_context(cp):
    prefixes=('math_input_encoders.','math_input_projections.','math_role_heads.')
    old={**cp,'format':'tsi_math_student_joint_v1','weights':{k:v for k,v in cp['weights'].items() if not k.startswith(prefixes)}}
    model=extend_math_context(restore_math_student(old));model.load_state_dict(cp['weights'],strict=True);return model.eval()
