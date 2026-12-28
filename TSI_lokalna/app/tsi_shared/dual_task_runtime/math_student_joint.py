"""Solver-supervised neural math readout over both TSI cores; no inference solver."""
import torch
from torch import nn
from rehearsed_joint import RehearsedJoint,restore_rehearsed
from full_text_source import FullTextSource

class MathStudentJoint(RehearsedJoint):
    def math_features(self,tokens,prefixes,groups):
        return tuple(FullTextSource.represent(core,tokens,prefixes,groups)[1] for core in self.cores)
    def math_logits(self,first,second):
        a=self.sync_logit.sigmoid()
        fused=a*(first+self.math_adapters[0](first))+(1-a)*(second+self.math_adapters[1](second))
        return self.cores[1].base.output(fused)
    @torch.inference_mode()
    def answer_math(self,prompt,max_new_tokens=16):
        if not isinstance(prompt,str) or not prompt.strip():raise ValueError('Empty math prompt')
        tok=self._tokenizer
        bos,user,assistant,eos=[tok.token_to_id(s) for s in ('[BOS]','[USER]','[ASSISTANT]','[EOS]')]
        ids=[bos,user]+tok.encode(prompt).ids+[assistant];prefix=len(ids)
        if prefix>=self.config['context']:raise ValueError('Math prompt leaves no answer budget')
        self.eval();generated=[];ended=False;device=next(self.parameters()).device
        for _ in range(min(max_new_tokens,self.config['context']-prefix)):
            x=torch.tensor([ids],device=device);p=torch.tensor([prefix],device=device);g=torch.zeros_like(x)
            first,second=self.math_features(x,p,g);token=int(self.math_logits(first,second)[0,-1].argmax())
            if token==eos:ended=True;break
            ids.append(token);generated.append(token)
        return {'text':tok.decode(generated),'ended_with_eos':ended,'active_cores':[1,2],'solver_used_at_inference':False}
    def checkpoint(self,template,step):
        cp=super().checkpoint(template,step);cp['format']='tsi_math_student_joint_v1';return cp

def extend_math_student(model):
    model.__class__=MathStudentJoint;width=model.cores[1].width
    model.math_adapters=nn.ModuleList([nn.Sequential(nn.Linear(width,256),nn.GELU(),nn.Linear(256,width)) for _ in range(2)])
    for adapter in model.math_adapters:nn.init.zeros_(adapter[-1].weight);nn.init.zeros_(adapter[-1].bias)
    return model.eval()

def restore_math_student(cp):
    old={**cp,'format':'tsi_rehearsed_joint_v1','weights':{k:v for k,v in cp['weights'].items() if not k.startswith('math_adapters.')}}
    model=extend_math_student(restore_rehearsed(old));model.load_state_dict(cp['weights'],strict=True);return model.eval()
