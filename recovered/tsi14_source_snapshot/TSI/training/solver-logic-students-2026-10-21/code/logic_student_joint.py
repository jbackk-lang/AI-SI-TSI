"""Neural Kleene student; exact logic is a teacher, never an inference call."""
import torch
from torch import nn
from native_generator import Block
from full_text_source import FullTextSource
from rehearsed_joint import RehearsedJoint

class LogicTutorMixin:
    def logic_features(self,tokens,prefixes):
        groups=torch.zeros_like(tokens);features=[]
        for core in self.cores:
            _,h=FullTextSource.represent(core,tokens,prefixes,groups)
            emb=core.base.embedding(tokens)+core.base.position(torch.arange(tokens.shape[1],device=tokens.device))
            features.append((emb,h[torch.arange(len(tokens),device=tokens.device),prefixes-1]))
        return features
    def logic_logits(self,features,prefixes,return_aux=False):
        outputs=[];aux=[]
        for i,(emb,summary) in enumerate(features):
            latent=self.logic_encoders[i](emb)[torch.arange(len(emb),device=emb.device),prefixes-1]
            outputs.append(self.logic_heads[i](torch.cat((latent,summary),-1)))
            aux.append(self.logic_inner_heads[i](latent))
        mix=self.logic_mix.sigmoid();logits=mix*outputs[0]+(1-mix)*outputs[1]
        return (logits,aux) if return_aux else logits
    @torch.inference_mode()
    def answer_logic(self,prompt):
        if not isinstance(prompt,str) or not prompt.strip():raise ValueError('Empty logic prompt')
        tok=self._tokenizer;ids=[tok.token_to_id('[BOS]'),tok.token_to_id('[USER]')]+tok.encode(prompt).ids+[tok.token_to_id('[ASSISTANT]')]
        if len(ids)>self.config['context']:raise ValueError('Logic context overflow')
        device=next(self.parameters()).device;x=torch.tensor([ids],device=device);p=torch.tensor([len(ids)],device=device)
        self.eval();probs=self.logic_logits(self.logic_features(x,p),p).softmax(-1)[0]
        return {'text':['T','F','U'][int(probs.argmax())],'probabilities':probs.tolist(),'teacher_used_at_inference':False,'active_cores':[1,2]}
    def checkpoint(self,template,step):
        cp=super().checkpoint(template,step);cp.update(base_format=cp['format'],format='tsi_logic_student_joint_v1');return cp

class LogicRehearsedJoint(LogicTutorMixin,RehearsedJoint):pass

def extend_logic(model):
    from math_context_joint import MathContextJoint
    if isinstance(model,MathContextJoint):
        class LogicMathContextJoint(LogicTutorMixin,MathContextJoint):pass
        model.__class__=LogicMathContextJoint
    else:model.__class__=LogicRehearsedJoint
    width=model.cores[0].width
    model.logic_encoders=nn.ModuleList([nn.Sequential(nn.Linear(width,128),Block(128,4),Block(128,4),nn.LayerNorm(128)) for _ in range(2)])
    model.logic_heads=nn.ModuleList([nn.Sequential(nn.Linear(128+width,128),nn.GELU(),nn.Linear(128,3)) for _ in range(2)])
    model.logic_inner_heads=nn.ModuleList([nn.Linear(128,3) for _ in range(2)])
    model.logic_mix=nn.Parameter(torch.tensor(0.))
    return model.eval()

def restore_logic_student(cp):
    from joint_core import restore_joint
    old={**cp,'format':cp['base_format'],'weights':{k:v for k,v in cp['weights'].items() if not k.startswith('logic_')}}
    model=extend_logic(restore_joint(old));model.load_state_dict(cp['weights'],strict=True);return model.eval()
