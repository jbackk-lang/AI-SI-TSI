"""Inference-only beam comparison; no reference answers or output replacement."""
import torch
from dialogue_generator_20261101 import encode_dialogue
from dialogue_pointer_20261101 import PointerDecoderCache,readout
from tsi_rebuild_20261028.core import BOS,EOS,PAD,SEP,encode,decode

def reorder(cache,indices):
    cache.memory=cache.memory.index_select(0,indices)
    cache.padding=cache.padding.index_select(0,indices)
    cache.prefix_padding=cache.prefix_padding.index_select(0,indices)
    for state in cache.layers:
        for key in ('k','v','cross_k','cross_v'):
            if state[key] is not None:state[key]=state[key].index_select(0,indices)

@torch.no_grad()
def search(model,text,beams=6,max_tokens=112):
    if not 2<=beams<=12:raise ValueError('Use 2-12 beams')
    model.eval();device=next(model.parameters()).device
    wire=[BOS]+encode(text)+[SEP]
    if len(wire)>model.config['max_context']:raise ValueError('Input exceeds context')
    source=torch.tensor([wire]*beams,device=device)
    memory,padding=encode_dialogue(model,source)
    cache=PointerDecoderCache(model,memory,padding)
    tokens=torch.full((beams,1),BOS,dtype=torch.long,device=device)
    scores=torch.full((beams,),-torch.inf,device=device);scores[0]=0.
    sequences=[[] for _ in range(beams)];completed=[]
    for step in range(min(max_tokens,model.config['max_context'])):
        hidden=cache.step(tokens,step)
        lp=readout(model,hidden,source,cache.last_cross_attention).squeeze(1)
        lp[:,[PAD,BOS,SEP]]=-torch.inf
        values,positions=(scores[:,None]+lp).flatten().topk(min(2*beams,lp.numel()))
        parents=[];next_tokens=[];next_scores=[];next_sequences=[]
        for rank,(value,position) in enumerate(zip(values.tolist(),positions.tolist())):
            parent=position//260;token=position%260
            if token==EOS:
                if rank<beams:completed.append((sequences[parent],value))
            elif len(parents)<beams:
                parents.append(parent);next_tokens.append(token);next_scores.append(value)
                next_sequences.append(sequences[parent]+[token])
        if not parents:break
        indices=torch.tensor(parents,device=device)
        reorder(cache,indices);source=source.index_select(0,indices)
        tokens=torch.tensor(next_tokens,device=device)[:,None]
        scores=torch.tensor(next_scores,device=device);sequences=next_sequences
    def result(ids,score,finished):
        try:bytes(t-4 for t in ids).decode('utf-8');valid=True
        except UnicodeDecodeError:valid=False
        return dict(text=decode(ids),sum_log_probability=score,
            mean_log_probability=score/(len(ids)+1),length=len(ids),
            termination='model_eos' if finished else 'token_budget',utf8_valid=valid)
    candidates=[result(ids,value,True) for ids,value in completed]
    if not candidates:candidates=[result(ids,float(value),False) for ids,value in zip(sequences,scores)]
    # Length normalization is an inference choice, not a correctness verdict.
    ranked=sorted(candidates,key=lambda r:r['mean_log_probability'],reverse=True)
    unique=[];seen=set()
    for row in ranked:
        if row['text'] not in seen:unique.append(row);seen.add(row['text'])
    return dict(selected=unique[0],candidates=unique[:6],beams=beams,
        reference_answer_received=False,semantic_verification=False)
