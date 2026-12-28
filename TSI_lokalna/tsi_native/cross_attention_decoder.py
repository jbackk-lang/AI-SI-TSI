"""Native decoder with direct cross-attention to the two input encoders."""
import torch
from torch import nn
from native_generator import Generator

class CrossAttentionDecoder(Generator):
    def __init__(self,context_width=192,**config):
        super().__init__(**config)
        width=self.config['width'];layers=self.config['layers'];heads=self.config['heads']
        self.context_width=context_width
        self.cross_attention=nn.ModuleList([nn.MultiheadAttention(width,heads,kdim=context_width,vdim=context_width,batch_first=True,dropout=0.) for _ in range(layers)])
        self.cross_norm=nn.ModuleList([nn.LayerNorm(width) for _ in range(layers)])
        self.cross_gate=nn.Parameter(torch.zeros(layers))
        self.capture_cross_attention=False
        self.cross_attention_weights=[]
    def encode(self,x,memory=None,padding=None):
        if memory is None:return super().encode(x)
        if x.shape[1]>self.config['context']:raise ValueError('Context overflow')
        if memory.ndim!=3 or memory.shape[0]!=len(x) or memory.shape[-1]!=self.context_width:raise ValueError('Invalid encoder memory shape')
        if padding is None:padding=torch.zeros(memory.shape[:2],dtype=torch.bool,device=memory.device)
        if (~padding).sum(-1).eq(0).any():raise ValueError('Empty encoder memory')
        h=self.embedding(x)+self.position(torch.arange(x.shape[1],device=x.device))
        self.cross_attention_weights=[]
        for i,block in enumerate(self.blocks):
            h=block(h)
            attended,weights=self.cross_attention[i](self.cross_norm[i](h),memory,memory,key_padding_mask=padding,need_weights=self.capture_cross_attention)
            if self.capture_cross_attention:self.cross_attention_weights.append(weights)
            h=h+self.cross_gate[i].tanh()*attended
        return self.norm(h)
    def forward(self,x,memory=None,padding=None):return self.output(self.encode(x,memory,padding))

