"""Neural execution of a frozen request-local output matrix; no output override."""
import math
import torch
from torch.nn import functional as F
from .core import PAD,BOS,EOS,SEP,encode,decode


def prepare(source,matrix,max_context=96,target=None):
    if source.ndim!=1 or matrix.ndim!=2 or matrix.shape[1]!=2 or not len(matrix):raise ValueError('Invalid compiled plan')
    source=source.cpu();matrix=matrix.cpu()
    if int(matrix[-1,0])!=2 or int(matrix[-1,1])!=EOS or int((matrix[:,0]==2).sum())!=1:raise ValueError('Plan needs a single final STOP')
    if ((matrix[:,0]<0)|(matrix[:,0]>2)).any():raise ValueError('Unknown plan operation')
    literals=sorted(set(matrix[matrix[:,0]==1,1].tolist()))
    bank={v:1+len(source)+i for i,v in enumerate(literals)}
    eos_position=1+len(source)+len(literals)
    input_ids=[BOS]+source.tolist()+literals+[EOS,SEP]
    if len(input_ids)>max_context or len(matrix)>max_context:raise ValueError('Neural plan exceeds context; no data truncated')
    cursors=[]
    for op,value in matrix.tolist():
        if op==0:
            if not 0<=value<len(source) or not 4<=int(source[value])<260:raise ValueError('Invalid plan source position')
            cursors.append(value+1)
        elif op==1:
            if not 4<=value<260:raise ValueError('Invalid plan literal')
            cursors.append(bank[value])
        else:cursors.append(eos_position)
    result=dict(source=input_ids,cursors=cursors,operations=matrix[:,0].tolist())
    if target is not None:
        target=target.tolist() if isinstance(target,torch.Tensor) else target
        if len(target)!=len(matrix) or target[-1]!=EOS:raise ValueError('Invalid training reference')
        result['target']=target
    return result


def pack(items,device):
    if not items:raise ValueError('Empty plan batch')
    source=torch.full((len(items),max(len(r['source']) for r in items)),PAD,dtype=torch.long,device=device)
    count=max(len(r['cursors']) for r in items)
    cursors=torch.zeros(len(items),count,dtype=torch.long,device=device);ops=torch.full_like(cursors,2)
    target=torch.full_like(cursors,-100);prefix=torch.full_like(cursors,PAD)
    for i,row in enumerate(items):
        n=len(row['cursors']);source[i,:len(row['source'])]=torch.tensor(row['source'],device=device)
        cursors[i,:n]=torch.tensor(row['cursors'],device=device);ops[i,:n]=torch.tensor(row['operations'],device=device)
        if 'target' in row:
            target[i,:n]=torch.tensor(row['target'],device=device)
            prefix[i,:n]=torch.tensor([BOS]+row['target'][:-1],device=device)
    return source,prefix,target,cursors,ops


def features(model,memory,cursors,operations,source):
    if model.plan_operation is None:raise ValueError('Checkpoint has no neural plan decoder')
    selected=memory.gather(1,cursors[...,None].expand(-1,-1,memory.shape[-1]))
    if model.config.get('plan_raw_lane'):
        selected=selected+model.embedding(source).gather(1,cursors[...,None].expand(-1,-1,memory.shape[-1]))
    return selected+model.plan_operation(operations)


def readout(model,h,memory,source,cursors,plan_features,hint_strength,keys=None):
    if not 0<=hint_strength<=1:raise ValueError('Invalid plan hint strength')
    keys=model.copy_key(memory) if keys is None else keys
    if model.config.get('plan_raw_lane'):
        # A COPY instruction must retain the identity of the addressed byte.
        # The decoder contributes a bounded learned correction; no token is
        # selected or substituted here. Gate and argmax still choose output.
        raw=model.embedding(source)
        addressed=raw.gather(1,cursors[...,None].expand(-1,-1,raw.shape[-1]))
        query=addressed+.1*model.plan_query(h).tanh()
        scores=8*(F.normalize(query,dim=-1)@F.normalize(raw,dim=-1).transpose(1,2))
    else:scores=model.plan_query(h)@keys.transpose(1,2)/math.sqrt(h.shape[-1])
    prior=torch.zeros_like(scores).scatter(-1,cursors[...,None],1.)
    scores=scores+F.softplus(model.plan_pointer_bias)*hint_strength*prior
    allowed=(source>=4)|(source==EOS)
    attention=scores.masked_fill(~allowed[:,None,:],-torch.inf).softmax(-1)
    distribution=torch.zeros(*h.shape[:2],260,device=h.device,dtype=h.dtype)
    distribution.scatter_add_(2,source[:,None,:].expand(-1,h.shape[1],-1),attention)
    out=F.layer_norm(h+attention@memory,(h.shape[-1],));gate=model.plan_gate(out).sigmoid()
    vocabulary=model.output(out)
    vocabulary=vocabulary.masked_fill(torch.arange(260,device=h.device)[None,None,:].eq(PAD)|torch.arange(260,device=h.device)[None,None,:].eq(BOS)|torch.arange(260,device=h.device)[None,None,:].eq(SEP),-torch.inf)
    mixed=gate*distribution+(1-gate)*vocabulary.softmax(-1)
    return mixed.clamp_min(1e-12).log(),attention,gate


def forward_plan(model,source,prefix,cursors,operations,hint_strength=1.):
    memory,padding=model.encode_source(source)
    pf=features(model,memory,cursors,operations,source)
    h=model.embedding(prefix)*math.sqrt(model.config['width'])+model.answer_position(torch.arange(prefix.shape[1],device=prefix.device))
    h=h+model.plan_input(pf)
    causal=torch.ones(prefix.shape[1],prefix.shape[1],dtype=torch.bool,device=prefix.device).triu(1)
    h=model.decoder(h,memory,tgt_mask=causal,tgt_key_padding_mask=prefix==PAD,memory_key_padding_mask=padding)
    return readout(model,h,memory,source,cursors,pf,hint_strength)


@torch.no_grad()
def generate_plan(model,items,hint_strength=1.,use_cache=True):
    model.eval();device=next(model.parameters()).device
    inference_items=[{k:r[k] for k in ('source','cursors','operations')} for r in items]
    source,_,_,cursors,ops=pack(inference_items,device)
    if max(source.shape[1],cursors.shape[1])>model.config['max_context']:raise ValueError('Plan exceeds neural context')
    memory,padding=model.encode_source(source);pf=features(model,memory,cursors,ops,source);keys=model.copy_key(memory)
    if use_cache:
        from .incremental import DecoderCache
        cache=DecoderCache(model,memory,padding)
    prefix=torch.full((len(items),1),BOS,device=device,dtype=torch.long)
    result=[[] for r in items];finished=[False]*len(items)
    for j in range(cursors.shape[1]):
        if use_cache:
            h=cache.step(prefix[:,-1:],j,model.plan_input(pf[:,j:j+1]))
        else:
            emb=model.embedding(prefix)*math.sqrt(model.config['width'])+model.answer_position(torch.arange(j+1,device=device))
            causal=torch.ones(j+1,j+1,dtype=torch.bool,device=device).triu(1)
            h=model.decoder(emb+model.plan_input(pf[:,:j+1]),memory,tgt_mask=causal,tgt_key_padding_mask=prefix==PAD,memory_key_padding_mask=padding)[:,-1:]
        lp,_,_=readout(model,h,memory,source,cursors[:,j:j+1],pf[:,j:j+1],hint_strength,keys)
        tokens=lp[:,-1].argmax(-1)
        for i,token in enumerate(tokens.tolist()):
            if finished[i]:continue
            if token==EOS:finished[i]=True
            else:result[i].append(token)
        prefix=torch.cat((prefix,tokens[:,None]),1)
        if all(finished):break
    outputs=[]
    for row,tokens,done in zip(items,result,finished):
        raw=bytes(v-4 for v in tokens if v>=4)
        try:text=raw.decode('utf-8');valid=True
        except UnicodeDecodeError:text=raw.decode('utf-8',errors='replace');valid=False
        complete=done and len(tokens)+1==len(row['cursors'])
        outputs.append(dict(text=text,termination='model_eos' if done else 'plan_budget',neural_plan_used=True,
            plan_complete=complete,utf8_valid=valid,emitted_tokens=len(tokens),planned_tokens=len(row['cursors'])-1,
            token_ids=tokens+([EOS] if done else [])))
    return outputs


@torch.no_grad()
def execute_matrix(model,source,matrix,hint_strength=1.,chunk_bytes=64):
    """Execute a frozen long plan in bounded neural windows, preserving bytes.

    Only referenced source positions are loaded into each window. Internal
    window STOPs are removed; no content token is inserted or corrected.
    """
    if matrix.ndim!=2 or matrix.shape[1]!=2 or not len(matrix) or matrix[-1].tolist()!=[2,EOS]:raise ValueError('Invalid final plan STOP')
    if int((matrix[:,0]==2).sum())!=1:raise ValueError('Unexpected internal plan STOP')
    limit=min(chunk_bytes,model.config['max_context']-3)
    if limit<1:raise ValueError('Neural window too small')
    body=matrix[:-1].cpu();source=source.cpu();prepared=[]
    for offset in range(0,max(1,len(body)),limit):
        part=body[offset:offset+limit].clone()
        positions=sorted(set(part[part[:,0]==0,1].tolist())) if len(part) else []
        if any(i<0 or i>=len(source) for i in positions):raise ValueError('Window address outside source')
        mapping={value:i for i,value in enumerate(positions)}
        for j in range(len(part)):
            if int(part[j,0])==0:part[j,1]=mapping[int(part[j,1])]
        local=torch.cat((part,torch.tensor([[2,EOS]],dtype=torch.long)),0)
        compact=source[positions] if positions else torch.empty(0,dtype=torch.long)
        prepared.append(prepare(compact,local,model.config['max_context']))
    emitted=[];complete=True;executed=0
    for start in range(0,len(prepared),8):
        answers=model.generate_plan(prepared[start:start+8],hint_strength)
        for answer in answers:
            executed+=1;tokens=answer['token_ids']
            emitted.extend(tokens[:-1] if tokens and tokens[-1]==EOS else tokens)
            if not answer['plan_complete']:
                complete=False;break
        if not complete:break
    if complete:emitted.append(EOS)
    content=emitted[:-1] if complete else emitted
    raw=bytes(v-4 for v in content if v>=4)
    try:text=raw.decode('utf-8');valid=True
    except UnicodeDecodeError:text=raw.decode('utf-8',errors='replace');valid=False
    return dict(text=text,termination='model_eos' if complete else 'incomplete_window',token_ids=emitted,
        neural_plan_used=True,plan_complete=complete and len(content)==len(body),utf8_valid=valid,
        emitted_tokens=len(content),planned_tokens=len(body),neural_windows=executed,planned_windows=len(prepared))
