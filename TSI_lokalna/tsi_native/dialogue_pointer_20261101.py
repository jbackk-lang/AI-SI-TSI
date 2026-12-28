"""Learned pointer-generator for raw dialogue, with no supplied output plan."""
import math
import torch
from tsi_rebuild_20261028.incremental import DecoderCache


def readout(model,hidden,source,attention):
    probability=model.dialogue_output(hidden).softmax(-1)
    allowed=source>=4
    weights=attention.mean(1).masked_fill(~allowed[:,None,:],0.)
    weights=weights/weights.sum(-1,keepdim=True).clamp_min(1e-9)
    copied=torch.zeros_like(probability)
    copied.scatter_add_(2,source[:,None,:].expand(-1,hidden.shape[1],-1),weights)
    gate=model.dialogue_copy_gate(hidden).sigmoid()
    mixed=gate*copied+(1-gate)*probability
    return mixed.clamp_min(1e-12).log()


class PointerDecoderCache(DecoderCache):
    def attend(self,attention,q,k,v,allowed):
        if attention is self.model.decoder.layers[-1].multihead_attn:
            scores=(q@k.transpose(-2,-1))/math.sqrt(q.shape[-1])
            self.last_cross_attention=scores.masked_fill(~allowed,-torch.inf).softmax(-1)
        return super().attend(attention,q,k,v,allowed)
