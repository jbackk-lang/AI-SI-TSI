"""Explicit copy protocols and a loss that measures stopping separately."""
from torch.nn import functional as F
from .core import EOS,encode
from .fields import pack


def copy_example(value,style='plain'):
    if not isinstance(value,str) or not value:raise ValueError('Nonempty copy value required')
    if style=='plain':text=value+' ='
    elif style=='completion':text=value+' =\nwynik: '
    elif style=='echo':text=value+' = '+value+'\nwynik: '
    else:raise ValueError('Unknown copy protocol')
    if len(encode(text))+2>96:raise ValueError('Copy lesson exceeds source context')
    return dict(text=text,answer=value,start=1,style=style)


def pack_examples(rows,device='cpu'):return pack(rows,device)


def balanced_output_loss(logp,gate,target):
    """Half the objective measures content, half the one stop per example.

    A long row must not dilute the stop signal, and a short row must not vanish
    under many bytes from another row. No answer or stop token is forced.
    """
    token_loss=F.nll_loss(logp.transpose(1,2),target,ignore_index=-100,reduction='none')
    body=(target!=-100)&(target!=EOS);end=target==EOS
    if not (body.any(1).all() and (end.sum(1)==1).all()):raise ValueError('Expected content and exactly one stop per row')
    per_row_body=(token_loss*body).sum(1)/body.sum(1)
    per_row_end=(token_loss*end).sum(1)
    per_gate=F.binary_cross_entropy(gate.squeeze(-1),body.to(gate.dtype),reduction='none')
    gate_body=(per_gate*body).sum(1)/body.sum(1)
    gate_end=(per_gate*end).sum(1)
    return .5*(per_row_body.mean()+per_row_end.mean()),.5*(gate_body.mean()+gate_end.mean())
