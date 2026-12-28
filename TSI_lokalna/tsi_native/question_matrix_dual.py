"""Trainable question/source role matrix integrated with source-copy inference."""
import math,re,weakref
import torch
from torch import nn
from torch.nn import functional as F
from synchronized_dual import SynchronizedDualTSI

class QuestionSourceMatrix(nn.Module):
    def __init__(self,width):
        super().__init__();self.query=nn.Linear(width,width,bias=False);self.key=nn.Linear(width,width,bias=False)
        nn.init.eye_(self.query.weight);nn.init.eye_(self.key.weight)
        self.log_scale=nn.Parameter(torch.tensor(math.log(10.)))
        self.none_bias=nn.Parameter(torch.tensor(0.))
        self.gate_logit=nn.Parameter(torch.tensor(0.))
    def forward(self,query,pooled,present,old_selection):
        q=F.normalize(self.query(query),dim=-1);k=F.normalize(self.key(pooled),dim=-1)
        score=(q[:,None]*k).sum(-1)*self.log_scale.clamp(-4,5).exp()
        scores=torch.cat((self.none_bias.expand(len(q),1),score.masked_fill(~present,-1e4)),-1)
        mix=self.gate_logit.sigmoid()
        return (1-mix)*old_selection+mix*scores

class PointerPositionMatrix(nn.Module):
    def __init__(self,width,extent=64):
        super().__init__();self.extent=extent
        self.bias_table=nn.Parameter(torch.zeros(extent,extent))
        self.gate=nn.Linear(width,1);nn.init.zeros_(self.gate.weight);nn.init.zeros_(self.gate.bias)
        self.log_prior_gain=nn.Parameter(torch.tensor(0.))
    def _load_from_state_dict(self,state_dict,prefix,local_metadata,strict,missing_keys,unexpected_keys,error_msgs):
        table=state_dict.get(prefix+'bias_table')
        if table is not None and tuple(table.shape)!=tuple(self.bias_table.shape):
            if table.ndim!=2 or table.shape[0]!=table.shape[1] or not 1<=table.shape[0]<=4096:
                error_msgs.append(prefix+'invalid position matrix shape')
            else:
                self.extent=table.shape[0]
                self.bias_table=nn.Parameter(self.bias_table.new_empty(self.extent,self.extent))
        super()._load_from_state_dict(state_dict,prefix,local_metadata,strict,missing_keys,unexpected_keys,error_msgs)
    def expand(self,extent):
        if extent<self.extent or extent>4096:raise ValueError('Expansion must preserve the old matrix and stay within 4096 positions')
        if extent==self.extent:return
        old=self.bias_table.detach();n=self.extent
        # Extrapolate learned relative-position biases; preserve every old cell.
        relative=torch.stack([old.diagonal(offset=k).mean() for k in range(-n+1,n)])
        positions=torch.arange(extent,device=old.device)
        offset=(positions[None,:]-positions[:,None]).clamp(-n+1,n-1)+n-1
        enlarged=relative[offset].clone();enlarged[:n,:n]=old
        self.bias_table=nn.Parameter(enlarged);self.extent=extent
    def forward(self,h,prefixes,groups):
        rank=torch.zeros_like(groups)
        for sid in (1,2):rank=torch.where(groups==sid,(groups==sid).long().cumsum(-1)-1,rank)
        step=torch.arange(h.shape[1],device=h.device)[None]-prefixes[:,None]+1
        bias=self.bias_table[step.clamp(0,self.extent-1)[:,:,None],rank.clamp(0,self.extent-1)[:,None,:]]
        return self.gate(h).sigmoid()*bias

class QuestionMatrixDual(SynchronizedDualTSI):
    def __init__(self,checkpoint):
        synchronized=checkpoint.get('format')=='tsi_synchronized_dual_v1'
        plain={**checkpoint,'format':'tsi_dual_core_v1','weights':{k:v for k,v in checkpoint['weights'].items() if k!='sync_logit'}}
        super().__init__(plain)
        if synchronized:
            with torch.no_grad():self.sync_logit.copy_(checkpoint['weights']['sync_logit'])
        self.coupling_enabled=synchronized and checkpoint.get('coupling_enabled',True)
        self.question_reader=QuestionSourceMatrix(self.cores[1].width)
        self.source_feedback=nn.Linear(3,self.cores[1].width,bias=False)
        nn.init.zeros_(self.source_feedback.weight)
        self.source_position=PointerPositionMatrix(self.cores[1].width)
        self.source_attention_mode='global_prior'
        self._question_role_cache={};owner=weakref.ref(self)
        def forward(tokens,prefixes,groups,trace=False):return owner().matrix_forward(tokens,prefixes,groups,trace)
        self.cores[1].forward=forward
    def question_roles(self,tokens,prefixes):
        mask=torch.zeros_like(tokens,dtype=torch.bool)
        for row,p in enumerate(prefixes.tolist()):
            ids=tuple(tokens[row,2:p-1].tolist());cached=self._question_role_cache.get(ids)
            if cached is None:
                text=self._tokenizer.decode(list(ids));enc=self._tokenizer.encode(text)
                if enc.ids!=list(ids):raise ValueError('Question token round trip changed')
                candidates=list(re.finditer(r'(?im)^(?:Pytanie|Question)[ \t]*:[ \t]*([^\r\n]+)',text))
                if not candidates:candidates=list(re.finditer(r'(?im)^(?:Użytkownik|User)[ \t]*:[ \t]*([^\r\n]+)',text))
                indices=[]
                if candidates:
                    span=candidates[-1].span(1)
                    indices=[i+2 for i,(a,z) in enumerate(enc.offsets) if z>span[0] and a<span[1]]
                if not indices:
                    from source_spans import SOURCE_PATTERN
                    source_lines=[(m.start(),m.end()) for m in SOURCE_PATTERN.finditer(text)]
                    indices=[i+2 for i,(a,z) in enumerate(enc.offsets)
                             if text[a:z].strip() and not any(z>start and a<end for start,end in source_lines)]
                cached=indices if indices else [p-1]
                if len(self._question_role_cache)>=1024:self._question_role_cache.clear()
                self._question_role_cache[ids]=cached
            mask[row,cached]=True
        return mask
    def reader_features(self,tokens,prefixes,groups):
        core=self.cores[1];logits,h=core.represent(tokens,prefixes,groups)
        present=torch.stack([(groups==i).any(-1) for i in (1,2)],-1)
        query=h[torch.arange(len(h),device=h.device),prefixes-1]
        pooled=torch.stack([(h*(groups==i).to(h.dtype)[:,:,None]).sum(1)/(groups==i).sum(1).clamp_min(1)[:,None] for i in (1,2)],1)
        score=(core.select_query(query)[:,None]*core.select_key(pooled)).sum(-1)/core.width**.5
        old=torch.cat((core.none(query),score.masked_fill(~present,-1e4)),-1)
        # Read actual token embeddings; copy keys still predict the next token.
        emb=core.base.embedding(tokens);qmask=self.question_roles(tokens,prefixes)
        q=(emb*qmask[:,:,None]).sum(1)/qmask.sum(1).clamp_min(1)[:,None]
        roles=torch.cat((torch.zeros_like(groups[:,:1]),groups[:,:-1]),1)
        source=torch.stack([(emb*(roles==i).to(emb.dtype)[:,:,None]).sum(1)/(roles==i).sum(1).clamp_min(1)[:,None] for i in (1,2)],1)
        return logits,h,q,source,present,old
    def matrix_forward(self,tokens,prefixes,groups,trace=False):
        core=self.cores[1];logits,h,q,source,present,old=self.reader_features(tokens,prefixes,groups)
        selection=self.question_reader(q,source,present,old)
        return self.source_decode(h,selection,tokens,groups,prefixes=prefixes,trace=trace)
    def source_decode(self,h,selection,tokens,groups,prefixes=None,trace=False,return_aux=False):
        core=self.cores[1];prob=selection.softmax(-1)
        present=torch.stack([(groups==i).any(-1) for i in (1,2)],-1)
        # No-source slot cannot perturb ordinary, source-free generation.
        feedback=self.source_feedback(prob*prob.new_tensor([0.,1.,1.]))
        h=h+feedback[:,None,:]
        h=self.decode_context(h,prob,present)
        logits=core.base.output(h)
        attention=self.pointer_attention(h,selection,tokens,groups,prefixes)
        values=torch.cat((tokens[:,1:],tokens[:,-1:]),1)
        copy=torch.zeros_like(logits);copy.scatter_add_(2,values[:,None].expand(-1,h.shape[1],-1),attention)
        weight=self.copy_gate(h,tokens,prefixes,groups,selection=selection)*(1-prob[:,:1,None])*present.any(-1)[:,None,None]
        result=((1-weight)*logits.softmax(-1)+weight*copy).clamp_min(1e-12).log()
        if return_aux:return result,selection,{'attention':attention,'copy_weight':weight,'values':values}
        if trace:return result,selection,{'selected_source':int(selection[0].argmax()),'reader_matrix_mix':float(self.question_reader.gate_logit.sigmoid().detach())}
        return result,selection
    def decode_context(self,h,prob,present):
        return h
    def copy_gate(self,h,tokens,prefixes,groups,selection=None):
        return self.cores[1].gate(h).sigmoid()
    def pointer_attention(self,h,selection,tokens,groups,prefixes):
        core=self.cores[1];prob=selection.softmax(-1)
        present=torch.stack([(groups==i).any(-1) for i in (1,2)],-1)
        prior=prob.gather(1,groups);scores=core.query(h)@core.key(h).transpose(-1,-2)/core.width**.5
        gain=self.source_position.log_prior_gain.clamp(-2,3).exp()
        if self.source_attention_mode=='global_prior':
            scores=scores+gain*prior.clamp_min(1e-9).log()[:,None]
            if prefixes is not None:scores=scores+self.source_position(h,prefixes,groups)
            attention=scores.masked_fill((groups==0)[:,None],-1e4).softmax(-1)
        elif self.source_attention_mode=='conditional_source':
            if prefixes is not None:scores=scores+self.source_position(h,prefixes,groups)
            source_weights=(selection[:,1:]*gain).masked_fill(~present,-1e4).softmax(-1)
            attention=torch.zeros_like(scores)
            for sid in (1,2):
                within=scores.masked_fill((groups!=sid)[:,None],-1e4).softmax(-1)
                attention=attention+within*source_weights[:,sid-1,None,None]*present[:,sid-1,None,None]
        else:raise ValueError('Unknown source attention mode')
        return attention
    def checkpoint(self,template,step):
        payload=super().checkpoint(template,step);payload['format']='tsi_question_matrix_position_v1';payload['source_attention_mode']=self.source_attention_mode;return payload

def restore_question_matrix(checkpoint):
    if checkpoint.get('format') not in ('tsi_question_matrix_dual_v1','tsi_question_matrix_feedback_v1','tsi_question_matrix_position_v1'):raise ValueError('Unsupported question matrix format')
    old={**checkpoint,'format':'tsi_synchronized_dual_v1','weights':{k:v for k,v in checkpoint['weights'].items() if not k.startswith(('question_reader.','source_feedback.','source_position.'))}}
    model=QuestionMatrixDual(old)
    state=dict(checkpoint['weights'])
    if checkpoint['format']=='tsi_question_matrix_dual_v1':state['source_feedback.weight']=torch.zeros_like(model.source_feedback.weight)
    if checkpoint['format']!='tsi_question_matrix_position_v1':
        for key,value in model.state_dict().items():
            if key.startswith('source_position.'):state[key]=value
    model.load_state_dict(state,strict=True)
    model.coupling_enabled=checkpoint.get('coupling_enabled',True)
    model.source_attention_mode=checkpoint.get('source_attention_mode','global_prior')
    return model.eval()
