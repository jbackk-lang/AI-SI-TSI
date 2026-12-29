"""Trainable context encoder and bounded, request-local TIMDR diagnostics."""
from dataclasses import dataclass, asdict
import math
import torch
from torch import nn

@dataclass
class Config:
    d_model: int = 128
    n_heads: int = 4
    num_layers: int = 2
    dim_feedforward: int = 256
    max_length: int = 128

def finite_tensor(x, name):
    if not torch.isfinite(x).all():
        raise ValueError(name + ' contains non-finite values')

class SignalDiagnostics(nn.Module):
    def __init__(self, threshold=3.):
        super().__init__()
        self.register_buffer('threshold', torch.tensor(float(threshold)))

    def forward(self, h, padding):
        # Compare adjacent vectors before final encoder normalization.
        delta = (h[:, 1:] - h[:, :-1]).norm(dim=-1)
        valid = ~(padding[:, 1:] | padding[:, :-1])
        count = valid.sum(-1, keepdim=True)
        mean = (delta * valid).sum(-1, keepdim=True) / count.clamp_min(1)
        var = ((delta - mean).square() * valid).sum(-1, keepdim=True) / count.clamp_min(1)
        z = ((delta - mean) / var.sqrt().clamp_min(1e-6)).abs()
        z = z.masked_fill(~valid, 0)
        maximum = z.amax(-1) if z.shape[1] else h.new_zeros(h.shape[0])
        return dict(delta=delta, z_max=maximum, sufficient=count.squeeze(-1) >= 3,
                    anomaly=(maximum > self.threshold) & (count.squeeze(-1) >= 3))

class TimdrCoreTransformer(nn.Module):
    def __init__(self, config=None):
        super().__init__()
        self.config = config or Config()
        c = self.config
        if c.d_model % c.n_heads:
            raise ValueError('d_model must be divisible by n_heads')
        layer = nn.TransformerEncoderLayer(c.d_model, c.n_heads, c.dim_feedforward,
                    dropout=0., batch_first=True, norm_first=True, activation='gelu')
        self.encoder = nn.TransformerEncoder(layer, c.num_layers, enable_nested_tensor=False)
        self.final_norm = nn.LayerNorm(c.d_model)
        self.signal = SignalDiagnostics()
        self.meta = nn.Linear(4, 4)
        position = torch.arange(c.max_length).float().unsqueeze(1)
        frequency = torch.exp(torch.arange(0, c.d_model, 2).float() * (-math.log(10000.) / c.d_model))
        pe = torch.zeros(c.max_length, c.d_model)
        pe[:, 0::2] = torch.sin(position * frequency)
        pe[:, 1::2] = torch.cos(position * frequency[:pe[:, 1::2].shape[1]])
        self.register_buffer('positions', pe)

    def forward(self, x, meta_vec=None, step_id='context', padding_mask=None, causal=False, trace=True):
        if x.ndim != 3 or x.shape[-1] != self.config.d_model:
            raise ValueError('Expected [batch, sequence, d_model]')
        if not 1 <= x.shape[1] <= self.config.max_length:
            raise ValueError('Sequence outside configured limits')
        finite_tensor(x, 'x')
        if padding_mask is None:
            padding_mask = torch.zeros(x.shape[:2], dtype=torch.bool, device=x.device)
        if padding_mask.shape != x.shape[:2] or padding_mask.dtype != torch.bool:
            raise ValueError('Invalid padding mask')
        if padding_mask.all(-1).any():
            raise ValueError('Empty sequence')
        mask = torch.ones(x.shape[1], x.shape[1], dtype=torch.bool, device=x.device).triu(1) if causal else None
        raw = self.encoder(x + self.positions[:x.shape[1]], mask=mask, src_key_padding_mask=padding_mask)
        h = self.final_norm(raw).masked_fill(padding_mask.unsqueeze(-1), 0)
        signal = self.signal(raw, padding_mask)
        entries = []
        if trace:
            entries.append(dict(step_id=step_id, branch='M/S', operator='VECTOR_CHANGE_DIAGNOSTIC',
                status='EXPLORATORY', params=dict(threshold=float(self.signal.threshold), calibration='unvalidated'),
                result={k:v.detach().cpu().tolist() for k,v in signal.items() if k != 'delta'}))
        meta = None
        if meta_vec is not None:
            if meta_vec.shape != (len(x), 4):
                raise ValueError('Expected meta [batch,4]')
            finite_tensor(meta_vec, 'meta')
            meta = self.meta(meta_vec)
            if trace:
                entries.append(dict(step_id=step_id, branch='META', operator='LEARNED_PROJECTION',
                    status='EXPLORATORY', params=dict(calibration='no phase interpretation'),
                    result=dict(evolved=meta.detach().cpu().tolist())))
        return dict(h=h, signal=signal, meta=meta, trace=entries)

class ContextReader(nn.Module):
    """T/F/U classifier over a bounded tokenized statement context and query."""
    def __init__(self, vocab_size, config=None):
        super().__init__()
        self.core = TimdrCoreTransformer(config)
        c = self.core.config
        self.embedding = nn.Embedding(vocab_size, c.d_model, padding_idx=0)
        self.head = nn.Linear(c.d_model, 3)

    def forward(self, ids, trace=False):
        out = self.core(self.embedding(ids), padding_mask=ids.eq(0), trace=trace)
        out['logits'] = self.head(out['h'][:,0])
        return out

class MatrixContextReader(nn.Module):
    """Query-aligned role matrix adapter; equality channels are explicit inputs."""
    def __init__(self, config=None):
        super().__init__()
        self.core=TimdrCoreTransformer(config)
        width=self.core.config.d_model
        self.input=nn.Linear(4,width)
        self.query=nn.Parameter(torch.zeros(1,1,width))
        self.head=nn.Linear(width,3)

    def forward(self, matrix, padding=None, trace=False):
        if padding is None:padding=matrix.abs().sum(-1).eq(0)
        x=torch.cat([self.query.expand(len(matrix),-1,-1),self.input(matrix)],1)
        padding=torch.cat([torch.zeros(len(matrix),1,dtype=torch.bool,device=matrix.device),padding],1)
        out=self.core(x,padding_mask=padding,trace=trace)
        out['logits']=self.head(out['h'][:,0])
        return out

def role_matrix(facts, query):
    """Four transparent channels: actor match, object match, positive, negative."""
    a,b=query
    return [[float(aa==a),float(bb==b),float(positive),float(not positive)] for aa,bb,positive in facts]
