"""Structured key/value roles, with learned retrieval and learned output-role gating."""
import math,re
import torch
from torch import nn
from torch.nn import functional as F
from question_matrix_dual import QuestionMatrixDual
from source_spans import SOURCE_PATTERN
from definition_entry_spans import definition_entry_spans

class DefinitionReader(nn.Module):
    def __init__(self,width):
        super().__init__();self.query=nn.Linear(width,width,bias=False);self.key=nn.Linear(width,width,bias=False)
        nn.init.eye_(self.query.weight);nn.init.eye_(self.key.weight)
        self.log_scale=nn.Parameter(torch.tensor(math.log(10.)));self.mix_logit=nn.Parameter(torch.tensor(0.))
    def forward(self,q,keys,has_keys,present,base):
        score=(F.normalize(self.query(q),dim=-1)[:,None]*F.normalize(self.key(keys),dim=-1)).sum(-1)*self.log_scale.clamp(-4,5).exp()
        score=score.masked_fill(~present,-1e4)
        mix=self.mix_logit.sigmoid();cond=(1-mix)*base[:,1:].log_softmax(-1)+mix*score
        # Keep the learned no-source probability; redistribute its source complement.
        source=base[:,1:].logsumexp(-1,keepdim=True)+cond.log_softmax(-1)
        selected=torch.cat((base[:,:1],source),-1)
        return torch.where(has_keys.any(-1)[:,None],selected,base)

class DefinitionMatrixDual(QuestionMatrixDual):
    def __init__(self,checkpoint):
        old={**checkpoint,'format':'tsi_synchronized_dual_v1','weights':{k:v for k,v in checkpoint['weights'].items() if not k.startswith(('question_reader.','source_feedback.','source_position.'))}}
        super().__init__(old);self.load_state_dict(checkpoint['weights'],strict=True)
        self.coupling_enabled=checkpoint.get('coupling_enabled',True);self.source_attention_mode=checkpoint.get('source_attention_mode','conditional_source')
        width=self.cores[1].width;self.definition_reader=DefinitionReader(width)
        self.definition_role=nn.Linear(width,2);nn.init.zeros_(self.definition_role.weight);nn.init.zeros_(self.definition_role.bias)
        self.definition_copy_gate=nn.Linear(width+3,1);nn.init.zeros_(self.definition_copy_gate.weight);nn.init.zeros_(self.definition_copy_gate.bias)
        self._definition_cache={}
    def definition_roles(self,tokens,prefixes,groups):
        keys=torch.zeros_like(groups);values=groups.clone()
        if prefixes is None:return keys,values
        for row,p in enumerate(prefixes.tolist()):
            ids=tuple(tokens[row,2:p-1].tolist());spans=self._definition_cache.get(ids)
            if spans is None:
                text=self._tokenizer.decode(list(ids));enc=self._tokenizer.encode(text)
                if enc.ids!=list(ids):raise ValueError('Definition token round trip changed')
                spans=[]
                for source in SOURCE_PATTERN.finditer(text):
                    offset=source.start(2)
                    if getattr(self,'natural_definition_entries',False):
                        entries=definition_entry_spans(source[2])
                    else:
                        part=re.fullmatch(r'([^:\r\n]+):[ \t]*(\S[^\r\n]*)',source[2])
                        entries=[(part.span(1),part.span(2))] if part else []
                    for k,v in entries:
                        key_indices=[i+1 for i,(a,z) in enumerate(enc.offsets) if z>offset+k[0] and a<offset+k[1]]
                        value_indices=[i+1 for i,(a,z) in enumerate(enc.offsets) if z>offset+v[0] and a<offset+v[1]]
                        spans.append((int(source[1]),key_indices,value_indices))
                if len(self._definition_cache)>=1024:self._definition_cache.clear()
                self._definition_cache[ids]=spans
            natural=getattr(self,'natural_definition_entries',False)
            if natural:
                for sid in {sid for sid,_,_ in spans}:values[row,groups[row]==sid]=0
            for sid,ki,vi in spans:
                if not natural:values[row,groups[row]==sid]=0
                keys[row,ki]=sid;values[row,vi]=sid
        return keys,values
    def definition_features(self,tokens,prefixes,groups):
        key_groups,value_groups=self.definition_roles(tokens,prefixes,groups)
        emb=self.cores[1].base.embedding(tokens);qmask=self.question_roles(tokens,prefixes)
        q=(emb*qmask[:,:,None]).sum(1)/qmask.sum(1).clamp_min(1)[:,None]
        actual=torch.cat((torch.zeros_like(key_groups[:,:1]),key_groups[:,:-1]),1)
        present=torch.stack([(groups==sid).any(-1) for sid in (1,2)],-1)
        has=torch.stack([(key_groups==sid).any(-1) for sid in (1,2)],-1)
        pooled=torch.stack([(emb*(actual==sid)[:,:,None]).sum(1)/(actual==sid).sum(1).clamp_min(1)[:,None] for sid in (1,2)],1)
        return q,pooled,has,present,key_groups,value_groups
    def definition_selection(self,base,tokens,prefixes,groups):
        q,keys,has,present,_,_=self.definition_features(tokens,prefixes,groups)
        return self.definition_reader(q,keys,has,present,base)
    def matrix_forward(self,tokens,prefixes,groups,trace=False):
        _,h,q,source,present,old=self.reader_features(tokens,prefixes,groups)
        base=self.question_reader(q,source,present,old)
        selected=self.definition_selection(base,tokens,prefixes,groups)
        return self.source_decode(h,selected,tokens,groups,prefixes=prefixes,trace=trace)
    def copy_gate(self,h,tokens,prefixes,groups,selection=None):
        original=super().copy_gate(h,tokens,prefixes,groups)
        q,_,has_by_source,present,keys,values=self.definition_features(tokens,prefixes,groups);has=keys.any(-1)
        if prefixes is None:return original
        source_weights=selection[:,1:].masked_fill(~present,-1e4).softmax(-1)
        expected=torch.zeros(len(h),device=h.device)
        for sid in (1,2):
            lengths=torch.stack([(g==sid).sum(-1) for g in (keys,values)],-1).to(h.dtype)
            rw=self.definition_role(q).masked_fill(lengths==0,-1e4).softmax(-1)
            expected=expected+source_weights[:,sid-1]*(rw*lengths).sum(-1)
        step=(torch.arange(h.shape[1],device=h.device)[None]-prefixes[:,None]+1).clamp_min(0).to(h.dtype)
        length=expected[:,None].expand_as(step)
        progress=torch.stack((step,length,(step-length).clamp(-8,8)),-1)
        new=(self.definition_gate_logits(h)+self.definition_copy_gate(torch.cat((h,progress),-1))).sigmoid()
        return torch.where(has[:,None,None],new,original)
    def definition_gate_logits(self,h):
        return self.cores[1].gate(h)
    def definition_pointer_components(self):
        return self.cores[1].query,self.cores[1].key,self.source_position
    def pointer_attention(self,h,selection,tokens,groups,prefixes):
        original=super().pointer_attention(h,selection,tokens,groups,prefixes)
        q,_,has,present,key_groups,value_groups=self.definition_features(tokens,prefixes,groups)
        if not bool(has.any()):return original
        core=self.cores[1];query,key,position=self.definition_pointer_components()
        scores=query(h)@key(h).transpose(-1,-2)/core.width**.5
        gain=position.log_prior_gain.clamp(-2,3).exp()
        weights=(selection[:,1:]*gain).masked_fill(~present,-1e4).softmax(-1)
        role_logits=self.definition_role(q);attention=torch.zeros_like(scores)
        for sid in (1,2):
            role_present=torch.stack([(g==sid).any(-1) for g in (key_groups,value_groups)],-1)
            role_weights=role_logits.masked_fill(~role_present,-1e4).softmax(-1)
            for role,g in enumerate((key_groups,value_groups)):
                local=scores+position(h,prefixes,g)
                within=local.masked_fill((g!=sid)[:,None],-1e4).softmax(-1)
                attention=attention+within*weights[:,sid-1,None,None]*role_weights[:,role,None,None]*role_present[:,role,None,None]
        return torch.where(has.any(-1)[:,None,None],attention,original)
    def checkpoint(self,template,step):
        payload=super().checkpoint(template,step);payload['format']='tsi_definition_matrix_dual_v1';return payload

def restore_definition_matrix(checkpoint):
    if checkpoint.get('format')!='tsi_definition_matrix_dual_v1':raise ValueError('Unsupported definition matrix format')
    old={**checkpoint,'format':'tsi_question_matrix_position_v1','weights':{k:v for k,v in checkpoint['weights'].items() if not k.startswith(('definition_reader.','definition_role.','definition_copy_gate.'))}}
    model=DefinitionMatrixDual(old);model.load_state_dict(checkpoint['weights'],strict=True);return model.eval()
