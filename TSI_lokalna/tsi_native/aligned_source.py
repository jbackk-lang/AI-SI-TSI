"""Explicit alignment between source values, their representations and copy keys."""
import types
import torch
from full_text_source import restore_full_text

def aligned_forward(self,tokens,prefixes,groups,trace=False,training_aux=False):
    logits,h=self.represent(tokens,prefixes,groups)
    b,n,_=h.shape
    # groups[j] describes tokens[j+1]; both keys and pooling must use h[j+1].
    value_h=torch.cat((h[:,1:],h[:,-1:]),1)
    values=torch.cat((tokens[:,1:],tokens[:,-1:]),1)
    query=h[torch.arange(b,device=h.device),prefixes-1]
    present=torch.stack([(groups==i).any(-1) for i in (1,2)],-1)
    pooled=torch.stack([(value_h*(groups==i).to(h.dtype)[:,:,None]).sum(1)/(groups==i).sum(1).clamp_min(1)[:,None] for i in (1,2)],1)
    select=(self.select_query(query)[:,None]*self.select_key(pooled)).sum(-1)/self.width**.5
    selection=torch.cat((self.none(query),select.masked_fill(~present,-1e4)),-1)
    probabilities=selection.softmax(-1)
    prior=probabilities.gather(1,groups)
    keys=value_h if self._source_copy_value_keys else h
    scores=self.query(h)@self.key(keys).transpose(-1,-2)/self.width**.5
    scores=(scores+prior.clamp_min(1e-9).log()[:,None]).masked_fill((groups==0)[:,None],-1e4)
    attention=scores.softmax(-1)
    copy=torch.zeros_like(logits)
    copy.scatter_add_(2,values[:,None].expand(-1,n,-1),attention)
    copy_weight=self.gate(h).sigmoid()*(1-probabilities[:,:1,None])*present.any(-1)[:,None,None]
    result=((1-copy_weight)*logits.softmax(-1)+copy_weight*copy).clamp_min(1e-12).log()
    if training_aux:return result,selection,{'attention':attention,'values':values,'key_hidden':keys,'source_value_hidden':value_h}
    if trace:
        index=int(result[0,-1].argmax());eligible=(values[0]==index)&(groups[0]>0);positions=torch.where(eligible)[0];source=None
        if len(positions):
            position=int(positions[attention[0,-1,positions].argmax()]);source={'key_position':position+1,'value_position':position+1,'source_id':int(groups[0,position])}
        return result,selection,{'next_token_id':index,'copied_from':source,'selected_source':int(selection[0].argmax())}
    return result,selection

def attach_alignment(model,copy_values=True):
    model._prompt_memory_cache.clear()
    model.forward=types.MethodType(aligned_forward,model)
    model._source_copy_value_keys=copy_values
    return model

def restore_aligned(checkpoint):
    if checkpoint.get('source_key_alignment')!='source-value-v1':raise ValueError('Missing source alignment marker')
    return attach_alignment(restore_full_text(checkpoint),checkpoint.get('copy_key_mode','value')=='value')
