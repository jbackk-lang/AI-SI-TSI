"""Research-only internal connection of learned selectors to decoder memory.

No answer strings or hard-coded word meanings are used. Zero initialization
preserves the parent exactly. The legacy pointer decoder remains independent.
"""
import torch
from torch import nn

def attach_matrix_memory(runtime,natural_entries=False):
    if hasattr(runtime.decoder,'matrix_memory_projection'):
        raise ValueError('Matrix memory already attached')
    reference=next(runtime.decoder.parameters())
    projection=nn.Linear(7,runtime.encoders.cores[1].width,bias=False).to(reference)
    nn.init.zeros_(projection.weight)
    runtime.decoder.matrix_memory_projection=projection
    runtime.encoders.natural_definition_entries=bool(natural_entries)
    runtime.encoders._definition_cache.clear()
    return runtime

def matrix_memory_features(source,tokens,prefixes,groups,h):
    """Learned features shared by the live path and frozen-encoder warm-up."""
    core=source.cores[1];batch=torch.arange(len(h),device=h.device)
    present=torch.stack([(groups==i).any(-1) for i in (1,2)],-1)
    query=h[batch,prefixes-1]
    pooled=torch.stack([(h*(groups==i)[:,:,None]).sum(1)/(groups==i).sum(1).clamp_min(1)[:,None] for i in (1,2)],1)
    score=(core.select_query(query)[:,None]*core.select_key(pooled)).sum(-1)/core.width**.5
    old=torch.cat((core.none(query),score.masked_fill(~present,-1e4)),-1)
    emb=core.base.embedding(tokens);qmask=source.question_roles(tokens,prefixes)
    q=(emb*qmask[:,:,None]).sum(1)/qmask.sum(1).clamp_min(1)[:,None]
    roles=torch.cat((torch.zeros_like(groups[:,:1]),groups[:,:-1]),1)
    pooled_emb=torch.stack([(emb*(roles==i)[:,:,None]).sum(1)/(roles==i).sum(1).clamp_min(1)[:,None] for i in (1,2)],1)
    base=source.question_reader(q,pooled_emb,present,old)
    selection=source.definition_selection(base,tokens,prefixes,groups).softmax(-1)
    prior=selection.gather(1,groups).unsqueeze(-1)
    role=source.definition_role(h).softmax(-1)
    gate=source.definition_gate_logits(h).sigmoid()
    features=torch.cat((selection[:,None,:].expand(-1,h.shape[1],-1),prior,role,gate),-1)
    return features,present.any(-1)[:,None,None]

def condition_matrix_memory(source,decoder,tokens,prefixes,groups,h,memory):
    features,present=matrix_memory_features(source,tokens,prefixes,groups,h)
    residual=decoder.matrix_memory_projection(features)
    # Source-free prompts keep exactly the original computation, even after training.
    residual=residual*present
    return memory+torch.cat((residual,residual),1)

def restore_matrix_runtime(raw):
    from ternary_readout_decoder import restore_readout
    if raw.get('format')!='tsi_matrix_memory_readout_v1':
        raise ValueError('Unknown matrix memory checkpoint')
    parent={**raw,'format':'tsi_ternary_readout_direct_v1',
            'generator_weights':{k:v for k,v in raw['generator_weights'].items() if not k.startswith('matrix_memory_projection.')}}
    runtime,guard=restore_readout(parent)
    attach_matrix_memory(runtime,natural_entries=raw.get('natural_definition_entries',False))
    runtime.decoder.load_state_dict(raw['generator_weights'],strict=True)
    return runtime,guard
