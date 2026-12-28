"""Expression-role attention mask separates logical data from instructions."""
import copy,torch
from torch import nn
from torch.nn import functional as F
from logic_student_joint import LogicTutorMixin,extend_logic

class LogicFrameEncoder(nn.Module):
    def __init__(self,previous):
        super().__init__();self.input=copy.deepcopy(previous[0]);self.blocks=nn.ModuleList([copy.deepcopy(previous[1]),copy.deepcopy(previous[2])]);self.norm=copy.deepcopy(previous[3])
    def forward(self,emb,valid):
        x=self.input(emb)
        for block in self.blocks:
            b,t,c=x.shape;q,k,v=block.qkv(block.norm1(x)).chunk(3,-1)
            q,k,v=[a.view(b,t,block.heads,c//block.heads).transpose(1,2) for a in (q,k,v)]
            a=F.scaled_dot_product_attention(q,k,v,attn_mask=valid[:,None,None,:],dropout_p=.1 if self.training else 0)
            x=x+block.proj(a.transpose(1,2).contiguous().view(b,t,c));x=x+block.ff(block.norm2(x))
        return self.norm(x)

class LogicFrameMixin:
    def logic_features(self,tokens,prefixes):
        features=LogicTutorMixin.logic_features(self,tokens,prefixes);mask=torch.zeros_like(tokens,dtype=torch.bool)
        for row,p in enumerate(prefixes.tolist()):
            ids=tokens[row,2:p-1].tolist();text=self._tokenizer.decode(ids);enc=self._tokenizer.encode(text)
            if enc.ids!=ids:raise ValueError('Logic role alignment changed')
            from logic_operator_joint import expression_span
            start,end=expression_span(text)
            for i,(a,z) in enumerate(enc.offsets):
                if z>start and a<end:mask[row,i+2]=True
            mask[row,p-1]=True
        return [(emb,summary,mask) for emb,summary in features]
    def logic_logits(self,features,prefixes,return_aux=False):
        outputs=[];aux=[]
        for i,(emb,summary,mask) in enumerate(features):
            latent=self.logic_encoders[i](emb,mask)[torch.arange(len(emb),device=emb.device),prefixes-1]
            outputs.append(self.logic_heads[i](torch.cat((latent,summary),-1)));aux.append(self.logic_inner_heads[i](latent))
        mix=self.logic_mix.sigmoid();logits=mix*outputs[0]+(1-mix)*outputs[1]
        return (logits,aux) if return_aux else logits
    def checkpoint(self,template,step):
        cp=super().checkpoint(template,step);cp['format']='tsi_logic_frame_joint_v2';return cp

def frame_logic(model):
    model.__class__=type('Framed'+model.__class__.__name__,(LogicFrameMixin,model.__class__),{})
    model.logic_encoders=nn.ModuleList([LogicFrameEncoder(e) for e in model.logic_encoders]);return model.eval()

def restore_logic_frame(cp):
    from joint_core import restore_joint
    plain={**cp,'format':cp['base_format'],'weights':{k:v for k,v in cp['weights'].items() if not k.startswith('logic_')}}
    model=frame_logic(extend_logic(restore_joint(plain)));model.load_state_dict(cp['weights'],strict=True);return model.eval()
