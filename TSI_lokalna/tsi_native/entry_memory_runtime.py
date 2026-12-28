"""Learned question-to-fact addressing inside the decoder memory path."""
import math,re,torch
from torch import nn
from torch.nn import functional as F
from definition_entry_spans import definition_entry_spans
from source_spans import SOURCE_PATTERN

WORD=re.compile(r"[^\W\d_]+(?:[-’'][^\W\d_]+)*",re.UNICODE)
QUESTION=re.compile(r'(?im)^(?:Użytkownik|User|Pytanie|Question):[ \t]*(.*)$')

class EntryAddressMatrix(nn.Module):
    def __init__(self,width):
        super().__init__();self.metric=nn.Linear(width,width,bias=False)
        nn.init.eye_(self.metric.weight)
        self.log_scale=nn.Parameter(torch.tensor(math.log(12.)))
        self.bias=nn.Parameter(torch.tensor(-8.))
    def forward(self,question_windows,key):
        if not len(question_windows):return key.sum()*0+self.bias-30
        q=F.normalize(self.metric(question_windows),dim=-1)
        k=F.normalize(self.metric(key),dim=-1)
        score=(q@k.T).max() if k.ndim==2 else (q*k).sum(-1).max()
        return self.log_scale.clamp(0,5).exp()*score+self.bias

class FocusedEntryAddressMatrix(EntryAddressMatrix):
    """Learn which query word window is requested from its neighboring words."""
    def __init__(self,width):
        super().__init__(width);self.width=width
        self.focus=nn.Sequential(nn.Linear(2*width+2,32),nn.Tanh(),nn.Linear(32,1))
        nn.init.zeros_(self.focus[-1].weight);nn.init.zeros_(self.focus[-1].bias)
    def forward(self,question_windows,key):
        if not len(question_windows):return key.sum()*0+self.bias-30
        q=F.normalize(self.metric(question_windows[:,:self.width]),dim=-1)
        k=F.normalize(self.metric(key),dim=-1)
        scores=(q@k.T).max(-1).values if k.ndim==2 else (q*k).sum(-1)
        prior=self.focus(question_windows[:,self.width:]).squeeze(-1).log_softmax(0)
        return torch.logsumexp(self.log_scale.clamp(0,5).exp()*scores+prior,0)+self.bias

class BoundaryEntryAddressMatrix(FocusedEntryAddressMatrix):
    """Learn word-boundary distinctions alongside semantic similarity."""
    def __init__(self,width):
        super().__init__(width);self.length_weights=nn.Parameter(torch.zeros(2))
    def forward(self,question_windows,key):
        if not len(question_windows):return key.sum()*0+self.bias-30
        q=F.normalize(self.metric(question_windows[:,:self.width]),dim=-1)
        k=F.normalize(self.metric(key[:,:self.width]),dim=-1)
        differences=(question_windows[:,None,self.width:self.width+2]-key[None,:,self.width:self.width+2]).abs()
        pair=self.log_scale.clamp(0,5).exp()*(q@k.T)+(differences*self.length_weights).sum(-1)
        prior=self.focus(question_windows[:,self.width+2:]).squeeze(-1).log_softmax(0)
        return torch.logsumexp(pair.max(-1).values+prior,0)+self.bias

def lexical_vectors(source,question,key):
    """Whole-word windows; token embeddings are read, not copied answer strings."""
    tok=source._tokenizer;embedding=source.cores[1].base.embedding
    words=[m.group().casefold() for m in WORD.finditer(question)]
    key_words=[m.group().casefold() for m in WORD.finditer(key)]
    length=len(key_words)
    def vector(text):
        ids=tok.encode(text).ids
        if not ids:raise ValueError('Empty lexical key')
        return embedding(torch.tensor(ids,device=embedding.weight.device)).mean(0)
    key_vector=vector(' '.join(key_words))
    morphology=getattr(source,'_entry_lexical_forms',None)
    version=getattr(source,'_entry_address_version',1)
    focused=version in (2,3)
    def represented(phrase):
        raw=vector(phrase)
        if version!=3:return raw
        lengths=raw.new_tensor([math.log1p(len(phrase)),math.log1p(len(tok.encode(phrase).ids))])
        return torch.cat((raw,lengths))
    if morphology is not None:
        keys=[represented(phrase) for phrase in morphology.phrases(key_words)]
        windows=[]
        for i in range(len(words)-length+1) if length else []:
            variants=morphology.phrases(words[i:i+length])
            if focused:
                before=vector(words[i-1]) if i else torch.zeros_like(key_vector)
                after=vector(words[i+length]) if i+length<len(words) else torch.zeros_like(key_vector)
                position=key_vector.new_tensor([i/max(1,len(words)-1),length/max(1,len(words))])
                context=torch.cat((before,after,position))
                windows.extend(torch.cat((represented(phrase),context)) for phrase in variants)
            else:windows.extend(vector(phrase) for phrase in variants)
        dimension=3*key_vector.numel()+2+(2 if version==3 else 0) if focused else key_vector.numel()
        return torch.stack(windows) if windows else key_vector.new_empty((0,dimension)),torch.stack(keys)
    windows=[vector(' '.join(words[i:i+length])) for i in range(len(words)-length+1)] if length else []
    return torch.stack(windows) if windows else key_vector.new_empty((0,key_vector.numel())),key_vector

def entry_layout(source,tokens,prefix):
    ids=tokens[2:int(prefix)-1].tolist();text=source._tokenizer.decode(ids)
    enc=source._tokenizer.encode(text)
    if enc.ids!=ids:raise ValueError('Entry token round trip changed')
    questions=QUESTION.findall(text);question=questions[-1] if questions else ''
    entries=[]
    for source_match in SOURCE_PATTERN.finditer(text):
        offset=source_match.start(2)
        for key,value in definition_entry_spans(source_match[2]):
            a,b=key;c,d=value
            if not WORD.search(source_match[2][a:b]):continue
            positions=[i+2 for i,(start,end) in enumerate(enc.offsets) if end>offset+c and start<offset+d]
            entries.append(dict(key=source_match[2][a:b],value=source_match[2][c:d],positions=positions))
    return question,entries

def entry_token_weights(source,address,tokens,prefixes):
    weights=source.cores[1].base.embedding.weight.new_zeros(tokens.shape)
    for row,prefix in enumerate(prefixes.tolist()):
        question,entries=entry_layout(source,tokens[row],prefix)
        if not question:continue
        for entry in entries:
            q,k=lexical_vectors(source,question,entry['key'])
            probability=address(q,k).sigmoid()
            # Zero outside facts; learned signed routing within each value span.
            weights[row,entry['positions']]=2*probability-1
    return weights

def entry_evidence_features(source,address,tokens,prefixes,include_scope=False,evidence_scope=False,include_absence=False):
    """Order-independent learned-fact moments, retaining repeated agreements.

    Provides features to the generator; never chooses an answer or truth label.
    """
    embedding=source.cores[1].base.embedding;width=embedding.embedding_dim
    summaries=[];coverage=embedding.weight.new_zeros(tokens.shape)
    for row,prefix in enumerate(prefixes.tolist()):
        question,entries=entry_layout(source,tokens[row],prefix);probabilities=[];values=[]
        for entry in entries if question else []:
            q,k=lexical_vectors(source,question,entry['key']);probabilities.append(address(q,k).sigmoid())
            ids=source._tokenizer.encode(entry['value'].casefold()).ids
            value=embedding(torch.tensor(ids,device=embedding.weight.device)).mean(0)
            values.append(F.normalize(value,dim=-1)*math.sqrt(width))
            coverage[row,entry['positions']]=1
        if not values:
            features=embedding.weight.new_zeros(2*width+3)
            if include_scope:
                features=torch.cat((features,features.new_tensor([float(evidence_scope)])))
                if evidence_scope:coverage[row,2:int(prefix)-1]=1
            if include_absence:features=torch.cat((features,features.new_tensor([float(evidence_scope)*math.sqrt(width)])))
            summaries.append(features);continue
        probability=torch.stack(probabilities);value=torch.stack(values);mass=probability.sum();confidence=probability.max()
        mean=(probability[:,None]*value).sum(0)/mass.clamp_min(1e-6)
        variance=(probability[:,None]*(value-mean).square()).sum(0)/mass.clamp_min(1e-6)
        features=torch.stack((mass.log1p(),confidence,mass.new_tensor(len(values)).log1p()))
        summary=torch.cat((mean*confidence,variance*confidence,features))
        if include_scope:summary=torch.cat((summary,summary.new_ones(1)))
        if include_absence:summary=torch.cat((summary,(1-confidence).reshape(1)*float(evidence_scope)*math.sqrt(width)))
        summaries.append(summary)
    return torch.stack(summaries),coverage

def attach_entry_evidence(runtime,include_scope=False,include_absence=False):
    if hasattr(runtime.decoder,'entry_evidence_projection'):raise ValueError('Evidence projection already attached')
    if include_absence and not include_scope:raise ValueError('Absence feature requires explicit source-task scope')
    width=runtime.encoders.cores[1].width;reference=next(runtime.decoder.parameters())
    layer=nn.Linear(2*width+3+int(include_scope)+int(include_absence),width,bias=False).to(reference);nn.init.zeros_(layer.weight)
    runtime.decoder.entry_evidence_projection=layer
    runtime.decoder.entry_evidence_scope_feature=include_scope
    runtime.decoder.entry_evidence_absence_feature=include_absence
    runtime.decoder.entry_evidence_absence_global=False
    return runtime

def upgrade_entry_evidence_scope(runtime):
    old=runtime.decoder.entry_evidence_projection
    if getattr(runtime.decoder,'entry_evidence_scope_feature',False):raise ValueError('Scope input already present')
    width=runtime.encoders.cores[1].width
    layer=nn.Linear(2*width+4,width,bias=False).to(old.weight)
    with torch.no_grad():
        layer.weight.zero_();layer.weight[:,:-1].copy_(old.weight)
    runtime.decoder.entry_evidence_projection=layer
    runtime.decoder.entry_evidence_scope_feature=True
    return runtime

def upgrade_entry_evidence_absence(runtime):
    if not getattr(runtime.decoder,'entry_evidence_scope_feature',False):raise ValueError('Source-task scope required')
    if getattr(runtime.decoder,'entry_evidence_absence_feature',False):raise ValueError('Absence feature already present')
    old=runtime.decoder.entry_evidence_projection
    layer=nn.Linear(old.in_features+1,old.out_features,bias=False).to(old.weight)
    with torch.no_grad():layer.weight.zero_();layer.weight[:,:-1].copy_(old.weight)
    runtime.decoder.entry_evidence_projection=layer
    runtime.decoder.entry_evidence_absence_feature=True
    return runtime

def attach_entry_memory(runtime,address_version=1):
    width=runtime.encoders.cores[1].width;reference=next(runtime.decoder.parameters())
    if hasattr(runtime.decoder,'entry_address'):raise ValueError('Entry memory already present')
    if address_version not in (1,2,3):raise ValueError('Unknown entry address version')
    runtime.encoders._entry_address_version=address_version
    address_type={1:EntryAddressMatrix,2:FocusedEntryAddressMatrix,3:BoundaryEntryAddressMatrix}[address_version]
    runtime.decoder.entry_address=address_type(width).to(reference)
    runtime.decoder.entry_memory_projection=nn.Linear(width,width,bias=False).to(reference)
    nn.init.zeros_(runtime.decoder.entry_memory_projection.weight)
    return runtime

def condition_entry_memory(runtime,tokens,prefixes,memory,evidence_scope=False):
    weights=entry_token_weights(runtime.encoders,runtime.decoder.entry_address,tokens,prefixes)
    weights=torch.cat((weights,weights),1).unsqueeze(-1)
    memory=memory+runtime.decoder.entry_memory_projection(memory)*weights
    if hasattr(runtime.decoder,'entry_evidence_projection'):
        summary,coverage=entry_evidence_features(runtime.encoders,runtime.decoder.entry_address,tokens,prefixes,include_scope=getattr(runtime.decoder,'entry_evidence_scope_feature',False),evidence_scope=evidence_scope,include_absence=getattr(runtime.decoder,'entry_evidence_absence_feature',False))
        coverage=torch.cat((coverage,coverage),1).unsqueeze(-1)
        layer=runtime.decoder.entry_evidence_projection
        if getattr(runtime.decoder,'entry_evidence_absence_global',False):
            local=F.linear(summary[:,:-1],layer.weight[:,:-1])
            absence=summary[:,-1,None]*layer.weight[:,-1]
            position=torch.arange(tokens.shape[1],device=tokens.device)[None]
            valid=(position>=2)&(position<prefixes[:,None]-1)
            valid=torch.cat((valid,valid),1).unsqueeze(-1)
            memory=memory+local[:,None,:]*coverage+absence[:,None,:]*valid
        else:memory=memory+layer(summary)[:,None,:]*coverage
    return memory

def restore_entry_runtime(raw):
    from ternary_readout_decoder import restore_readout
    if raw.get('format')!='tsi_entry_memory_readout_v1':raise ValueError('Unknown entry checkpoint')
    parent={**raw,'format':'tsi_ternary_readout_direct_v1','generator_weights':{k:v for k,v in raw['generator_weights'].items() if not k.startswith(('entry_address.','entry_memory_projection.','entry_evidence_projection.'))}}
    runtime,guard=restore_readout(parent);attach_entry_memory(runtime,address_version=raw.get('entry_address_version',1))
    if raw.get('entry_evidence_summary'):attach_entry_evidence(runtime,include_scope=raw.get('entry_evidence_scope_feature',False),include_absence=raw.get('entry_evidence_absence_feature',False))
    runtime.decoder.entry_evidence_absence_global=raw.get('entry_evidence_absence_global',False)
    runtime.decoder.load_state_dict(raw['generator_weights'],strict=True)
    if raw.get('entry_lexical_forms'):
        from pathlib import Path
        import hashlib
        from entry_lexical_forms import install_lexical_forms
        path=Path(__file__).resolve().parent/'data/entry_lexicon/forms.sqlite'
        if hashlib.sha256(path.read_bytes()).hexdigest()!=raw['entry_lexical_forms']['sha256']:raise ValueError('Morphology snapshot mismatch')
        install_lexical_forms(runtime,path)
    return runtime,guard
