"""Inference-only decoder KV cache, local to one generated response batch."""
import math
import torch
from torch.nn import functional as F


class DecoderCache:
    def __init__(self,model,memory,padding):
        if model.training:raise ValueError('KV caching is for evaluation only')
        self.model=model;self.memory=memory;self.padding=padding;self.layers=[];self.prefix_padding=None
        for layer in model.decoder.layers:
            if not layer.norm_first:raise ValueError('Expected pre-norm decoder')
            attention=layer.multihead_attn
            self.layers.append(dict(k=None,v=None,cross_k=self.project(attention,memory,1),
                                    cross_v=self.project(attention,memory,2)))

    @staticmethod
    def project(attention,value,part):
        width=attention.embed_dim
        bias=None if attention.in_proj_bias is None else attention.in_proj_bias[part*width:(part+1)*width]
        projected=F.linear(value,attention.in_proj_weight[part*width:(part+1)*width],bias)
        return projected.reshape(len(value),value.shape[1],attention.num_heads,attention.head_dim).transpose(1,2)

    @staticmethod
    def attend(attention,q,k,v,allowed):
        result=F.scaled_dot_product_attention(q,k,v,attn_mask=allowed,dropout_p=0.)
        result=result.transpose(1,2).reshape(len(result),1,attention.embed_dim)
        return F.linear(result,attention.out_proj.weight,attention.out_proj.bias)

    def step(self,token,index,extra_embedding=None):
        if token.shape[1]!=1:raise ValueError('Expected one new token per cache step')
        padding=token==0
        self.prefix_padding=padding if self.prefix_padding is None else torch.cat([self.prefix_padding,padding],1)
        if self.prefix_padding.shape[1]!=index+1:raise ValueError('Nonsequential cache use')
        model=self.model
        position=torch.tensor([index],device=token.device)
        x=model.embedding(token)*math.sqrt(model.config['width'])+model.answer_position(position)
        if extra_embedding is not None:x=x+extra_embedding
        for layer,state in zip(model.decoder.layers,self.layers):
            normalized=layer.norm1(x);attention=layer.self_attn
            q=self.project(attention,normalized,0);k=self.project(attention,normalized,1);v=self.project(attention,normalized,2)
            state['k']=k if state['k'] is None else torch.cat([state['k'],k],2)
            state['v']=v if state['v'] is None else torch.cat([state['v'],v],2)
            x=x+self.attend(attention,q,state['k'],state['v'],~self.prefix_padding[:,None,None,:])
            cross=layer.multihead_attn
            q=self.project(cross,layer.norm2(x),0)
            x=x+self.attend(cross,q,state['cross_k'],state['cross_v'],~self.padding[:,None,None,:])
            x=x+layer.linear2(layer.activation(layer.linear1(layer.norm3(x))))
        return model.decoder.norm(x) if model.decoder.norm is not None else x
