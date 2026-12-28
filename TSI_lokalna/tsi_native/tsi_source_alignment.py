"""Training-only supervision of source selection; never supplies an answer."""
import math
import torch
from torch.nn import functional as F


class SourceAlignmentTeacher:
    def __init__(self, cross_attention):
        self.module=cross_attention
        self.captured=None
        self.last_metrics=None
        self.handle=cross_attention.register_forward_pre_hook(self.capture,with_kwargs=True)

    def capture(self,module,inputs,kwargs):
        self.captured=(inputs[0],inputs[1])

    def close(self):
        self.handle.remove();self.captured=None

    def loss(self,rows,source):
        if self.captured is None:raise ValueError('No decoder cross-attention captured')
        q,k=self.captured;module=self.module;width=module.embed_dim
        bias=module.in_proj_bias
        q=F.linear(q,module.in_proj_weight[:width],None if bias is None else bias[:width])
        k=F.linear(k,module.in_proj_weight[width:2*width],None if bias is None else bias[width:2*width])
        q=q.reshape(len(rows),-1,module.num_heads,module.head_dim).transpose(1,2)
        k=k.reshape(len(rows),-1,module.num_heads,module.head_dim).transpose(1,2)
        scores=q@k.transpose(-1,-2)/math.sqrt(module.head_dim)
        scores=scores.masked_fill((source==0)[:,None,None,:],-torch.inf)
        # Heads can retain other roles: supervise their combined distribution.
        probabilities=scores.softmax(-1).mean(1)
        selected=[]
        for i,row in enumerate(rows):
            if row.get('task')!='lemma':continue
            span=row.get('source_span')
            if span is None:
                field={'NAZWA':'slowo','GRUPA':'czesc_mowy'}[row['field']]
                span=next(s for r in row['record_spans'] for s in r['fields'] if s['field']==field)
            expected=list(row['answer'].encode('utf-8'))
            start,end=span['byte_start']+1,span['byte_end']+1
            if source[i,start:end].tolist()!=[b+4 for b in expected]:
                raise ValueError('Alignment annotations do not match the actual source bytes')
            for j in range(len(expected)):
                selected.append(probabilities[i,j,start+j])
        if not selected:raise ValueError('No lexical alignment targets')
        mass=torch.stack(selected)
        loss=-mass.clamp_min(1e-12).log().mean()
        self.last_metrics=dict(target_bytes=len(selected),mean_target_attention=float(mass.detach().mean()),
                               alignment_loss=float(loss.detach()))
        return loss
