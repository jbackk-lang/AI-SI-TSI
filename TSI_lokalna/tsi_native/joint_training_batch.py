"""Batched joint training with real source gradients and per-example objectives."""
import torch
from torch.nn import functional as F
from source_role_groups import source_role_groups

class JointSequenceBatch:
    def __init__(self,source,decoder,tokenizer):
        self.source=source;self.decoder=decoder;self.tokenizer=tokenizer;self.inputs={}
    def encoded(self,row):
        prompt=row['prompt'];answer=row['answer'];key=(prompt,answer)
        if key not in self.inputs:
            st=self.source._tokenizer;enc=st.encode(prompt);tok=self.tokenizer
            src=[st.token_to_id('[BOS]'),st.token_to_id('[USER]')]+enc.ids+[st.token_to_id('[ASSISTANT]')]
            prefix=[tok.token_to_id('[BOS]'),tok.token_to_id('[USER]')]+tok.encode(prompt).ids+[tok.token_to_id('[ASSISTANT]')]
            gold=tok.encode(answer).ids+[tok.token_to_id('[EOS]')]
            if len(src)>=self.source.config['context'] or len(prefix)+len(gold)>self.decoder.config['context']:raise ValueError('Batch context overflow')
            self.inputs[key]=(src,source_role_groups(prompt,enc),prefix,gold)
        return self.inputs[key]
    def forward(self,rows):
        encoded=[self.encoded(row) for row in rows];b=len(rows)
        if not b:raise ValueError('Empty batch')
        device=next(self.decoder.parameters()).device;tok=self.tokenizer;st=self.source._tokenizer
        lengths=torch.tensor([len(r[0]) for r in encoded],device=device)
        smax=int(lengths.max());dmax=max(len(r[2])+len(r[3])-1 for r in encoded)
        src=torch.full((b,smax),st.token_to_id('[PAD]'),dtype=torch.long,device=device)
        groups=torch.zeros_like(src);ids=torch.full((b,dmax),tok.token_to_id('[PAD]'),dtype=torch.long,device=device)
        pad=torch.ones(b,smax,dtype=torch.bool,device=device)
        for i,(s,g,p,gold) in enumerate(encoded):
            src[i,:len(s)]=torch.tensor(s,device=device);groups[i,:len(g)]=torch.tensor(g,device=device)
            ids[i,:len(p)+len(gold)-1]=torch.tensor(p+gold[:-1],device=device)
            pad[i,2:len(s)-1]=False
        self.source.coupling_enabled=False
        memory=torch.cat([core.represent(src,lengths,groups)[1] for core in self.source.cores],1)
        if torch.is_grad_enabled() and any(p.requires_grad for p in self.source.parameters()):
            assert memory.requires_grad and memory.grad_fn is not None
        z=self.decoder(ids,memory,torch.cat([pad,pad],1))
        return [(z[i,len(p)-1:len(p)-1+len(gold)],torch.tensor(gold,device=device)) for i,(_,_,p,gold) in enumerate(encoded)]

def row_objective(z,gold,row,replay,teacher):
    if replay:
        value=F.cross_entropy(z,gold)+4*F.kl_div(z.log_softmax(-1),teacher[row['prompt']],reduction='batchmean')
        true=z.gather(-1,gold[:,None]).squeeze(-1)
        wrong=torch.zeros_like(z,dtype=torch.bool).scatter_(1,gold[:,None],True)
        return value+2*F.relu(.25-(true-z.masked_fill(wrong,float('-inf')).max(-1).values)).mean()
    errors=F.cross_entropy(z,gold,reduction='none');weights=torch.ones_like(errors)
    weights[:min(4,len(weights))]=2.;weights[-4:]=1.5
    return (errors*weights).sum()/weights.sum()
