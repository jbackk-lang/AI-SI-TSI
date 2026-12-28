"""Information-signal encoder implementing the user's TIMDR-inspired design.

Signal, geometry, modality and chronology remain distinct streams. Phase and
frequency describe learned information coordinates, not physical oscillations.
No context from another request is read by this module.
"""
from dataclasses import dataclass
import math
import torch
from torch import nn
from torch.nn import functional as F

@dataclass
class TIMDRState:
    representation: torch.Tensor
    signal: dict
    geometry: dict
    modal: dict
    chrono: dict

def backward_delta(value):
    return F.pad(value[:,:,1:]-value[:,:,:-1],(0,0,1,0))

def cosine_turn(delta,previous,eps=1e-6):
    """Preserve the numeric feature, but do not differentiate undefined turns.

    Consecutive equal byte embeddings produce an exactly zero displacement.
    Cosine's epsilon convention otherwise gives derivatives of order 1/eps
    there. A zero-length direction has no trainable angle. Detaching both
    directions only for such pairs retains checkpoint/inference compatibility;
    coordinates and curvature still have their ordinary gradient paths.
    """
    defined=(delta.norm(dim=-1)>eps)&(previous.norm(dim=-1)>eps)
    left=torch.where(defined[...,None],delta,delta.detach())
    right=torch.where(defined[...,None],previous,previous.detach())
    return F.cosine_similarity(left,right,dim=-1,eps=eps)

class TIMDRAttention(nn.Module):
    def __init__(self,width,heads):
        super().__init__();assert width%heads==0 and (width//2)%heads==0
        self.width=width;self.heads=heads;self.head_width=width//heads;self.history_width=width//2
        self.phase=nn.Linear(width,heads*2)
        self.confidence=nn.Linear(width,heads)
        self.coordinates=nn.Linear(width,heads*16)
        self.modal=nn.Linear(width,heads*4)
        self.history=nn.GRU(width,self.history_width,batch_first=True)
        self.value=nn.Linear(width,width);self.out_proj=nn.Linear(width,width)
        self.signal_value=nn.Linear(heads*5,width)
        self.geometry_value=nn.Linear(heads*18,width)
        self.modal_value=nn.Linear(heads*4,width)
        self.history_value=nn.Linear(self.history_width,width)
        self.value_norms=nn.ModuleList([nn.LayerNorm(width) for _ in range(4)])
        self.stream_logits=nn.Parameter(torch.zeros(heads,4))
        self.log_time_scale=nn.Parameter(torch.full((heads,),16.))
        self.ablate=None;self.diagnostics={};self.last_modal_logits=None

    def forward(self,x,padding):
        batch,length,width=x.shape;heads=self.heads
        valid=(~padding).to(x.dtype)
        split=x.reshape(batch,length,heads,self.head_width).permute(0,2,1,3)
        energy=split.square().mean(-1)
        phase_pair=self.phase(x).reshape(batch,length,heads,2).permute(0,2,1,3)
        phase=torch.atan2(phase_pair[...,0],phase_pair[...,1]+1e-6)
        previous=F.pad(phase[:,:,:-1],(1,0))
        frequency=torch.atan2((phase-previous).sin(),(phase-previous).cos())/math.pi
        frequency=frequency*(torch.arange(length,device=x.device)>0)
        confidence=self.confidence(x).sigmoid().permute(0,2,1)
        signal_score=(phase[:,:,:,None]-phase[:,:,None,:]).cos()
        signal_score=signal_score-(energy.log1p()[:,:,:,None]-energy.log1p()[:,:,None,:]).abs()
        signal_score=signal_score-(frequency[:,:,:,None]-frequency[:,:,None,:]).abs()+confidence[:, :,None,:].clamp_min(1e-6).log()
        signal_features=torch.stack((energy.log1p(),phase.sin(),phase.cos(),frequency,confidence),-1)

        coordinates=self.coordinates(x).reshape(batch,length,heads,16).permute(0,2,1,3)
        delta=backward_delta(coordinates);delta_previous=F.pad(delta[:,:,:-1],(0,0,1,0))
        curvature=(delta-delta_previous).norm(dim=-1)
        twist=1-cosine_turn(delta,delta_previous)
        interior=(torch.arange(length,device=x.device)>1).to(x.dtype)
        curvature=curvature*interior;twist=twist*interior
        distance=(coordinates.square().sum(-1)[:,:,:,None]+coordinates.square().sum(-1)[:,:,None,:]-2*coordinates@coordinates.transpose(-1,-2)).clamp_min(0)/16
        geometry_score=-distance-(curvature[:,:,:,None]-curvature[:,:,None,:]).abs()-(twist[:,:,:,None]-twist[:,:,None,:]).abs()
        geometry_features=torch.cat((coordinates,curvature[...,None],twist[...,None]),-1)

        modal_logits=self.modal(x).reshape(batch,length,heads,4).permute(0,2,1,3)
        truth_probabilities=modal_logits[...,:3].softmax(-1)
        possibility=modal_logits[...,3].sigmoid()
        modal_score=truth_probabilities@truth_probabilities.transpose(-1,-2)
        modal_score=modal_score-(possibility[:,:,:,None]-possibility[:,:,None,:]).abs()
        modal_features=torch.cat((truth_probabilities,possibility[...,None]),-1)
        self.last_modal_logits=(modal_logits[...,:3]*valid[:,None,:,None]).sum((1,2))/(valid.sum(1)[:,None]*heads).clamp_min(1)

        lengths=(~padding).sum(1)
        packed=nn.utils.rnn.pack_padded_sequence(x,lengths.cpu(),batch_first=True,enforce_sorted=False)
        history,last=self.history(packed)
        history,_=nn.utils.rnn.pad_packed_sequence(history,batch_first=True,total_length=length)
        trajectory=history.reshape(batch,length,heads,self.history_width//heads).permute(0,2,1,3)
        normalized=F.normalize(trajectory,dim=-1,eps=1e-6)
        lag=(torch.arange(length,device=x.device)[:,None]-torch.arange(length,device=x.device)[None,:]).abs().to(x.dtype)
        time_scale=F.softplus(self.log_time_scale)+1
        chrono_score=normalized@normalized.transpose(-1,-2)-lag[None,None]/time_scale[None,:,None,None]

        key_mask=(~padding)[:,None,None,:].to(x.dtype)
        def standardize(score):
            count=key_mask.sum(-1,keepdim=True).clamp_min(1)
            mean=(score*key_mask).sum(-1,keepdim=True)/count
            variance=((score-mean).square()*key_mask).sum(-1,keepdim=True)/count
            return (score-mean)/(variance+1e-4).sqrt()
        scores=torch.stack([standardize(v) for v in (signal_score,geometry_score,modal_score,chrono_score)],-1)
        weights=.1+.6*self.stream_logits.softmax(-1)
        names=('signal','geometry','modal','chrono')
        if self.ablate is not None:
            if self.ablate not in names:raise ValueError('Unknown stream ablation')
            mask=torch.ones(4,device=x.device);mask[names.index(self.ablate)]=0
            weights=weights*mask;weights=weights/weights.sum(-1,keepdim=True)
        score=(scores*weights[None,:,None,None,:]).sum(-1)
        attention=score.masked_fill(padding[:,None,None,:],-torch.inf).softmax(-1)
        values=self.value(x).reshape(batch,length,heads,self.head_width).permute(0,2,1,3)
        attended=(attention@values).permute(0,2,1,3).reshape(batch,length,width)
        def merge(features):return features.permute(0,2,1,3).reshape(batch,length,-1)
        updates=[self.signal_value(merge(signal_features)),self.geometry_value(merge(geometry_features)),
                 self.modal_value(merge(modal_features)),self.history_value(history)]
        mix=weights.mean(0)
        update=sum(mix[i]*self.value_norms[i](value) for i,value in enumerate(updates))
        output=(self.out_proj(attended)+update)*valid[...,None]
        state=TIMDRState(output,
            dict(energy=energy,phase=phase,frequency=frequency,confidence=confidence),
            dict(coordinates=coordinates,curvature=curvature,twist=twist),
            dict(truth_probabilities=truth_probabilities,possibility=possibility),
            dict(trajectory=history,last_state=last,time_scale=time_scale))
        self.diagnostics=dict(stream_weights={name:float(mix[i].detach()) for i,name in enumerate(names)},
            stream_update_rms={name:float(updates[i].detach().square().mean().sqrt()) for i,name in enumerate(names)},
            sequence_steps=length,history_is_request_local=True,phase_axis='learned information coordinates',
            frequency_unit='wrapped phase change per sequence step',absolute_positions_used=False)
        return output,state

class TIMDRLayer(nn.Module):
    def __init__(self,width,heads):
        super().__init__();self.self_attn=TIMDRAttention(width,heads)
        self.norm1=nn.LayerNorm(width);self.norm2=nn.LayerNorm(width)
        self.linear1=nn.Linear(width,width*4);self.linear2=nn.Linear(width*4,width)
        self.dropout=nn.Dropout(.05)
    def forward(self,x,padding):
        update,state=self.self_attn(self.norm1(x),padding)
        x=x+self.dropout(update)
        x=x+self.dropout(self.linear2(F.gelu(self.linear1(self.norm2(x)))))
        return x.masked_fill(padding[...,None],0),state

class TIMDREncoder(nn.Module):
    def __init__(self,width,heads,layers):
        super().__init__();self.layers=nn.ModuleList([TIMDRLayer(width,heads) for _ in range(layers)])
        self.norm=nn.LayerNorm(width);self.ablate=None;self.last_modal_logits=None
    def forward(self,x,src_key_padding_mask):
        for layer in self.layers:
            layer.self_attn.ablate=self.ablate
            x,state=layer(x,src_key_padding_mask)
        self.last_modal_logits=self.layers[-1].self_attn.last_modal_logits
        return self.norm(x)
