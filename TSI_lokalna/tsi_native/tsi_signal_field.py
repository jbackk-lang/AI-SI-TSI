"""Experimental information field: nature -> field -> existing neural analysis.

PARTICLE/WAVE/HYBRID describe discrete/continuous information structure here.
The detector is a transparent initial heuristic, not a learned meaning solver.
No dictionary answer, persistent memory write or physical classification occurs.
"""
from collections import Counter
import json,math,re
import torch
from torch.nn import functional as F

KINDS=('PARTICLE','WAVE','HYBRID')
TOKEN=re.compile(r'\w+|[^\w\s]',re.UNICODE)
TURN=re.compile(r'(?im)^\s*(?:ty|tsi|user|assistant|użytkownik|asystent)\s*:')

def describe_signal(text):
    if not isinstance(text,str) or not text.strip():raise ValueError('A nonempty signal is required')
    semantic=text;centres=[]
    if text.startswith('PYTANIE\n') and '\nSLOWNIK tsi.lexical-wire/1\n' in text:
        question,body=text[8:].split('\nSLOWNIK tsi.lexical-wire/1\n',1)
        pieces=[question];offset=len(text)-len(body)
        for line in body.splitlines(keepends=True):
            record=json.loads(line)
            pieces += [record.get('slowo','')]+record.get('znaczenia',[])
            needle='"slowo":'+json.dumps(record.get('slowo',''),ensure_ascii=False,separators=(',',':'))
            location=line.find(needle)
            if location>=0:
                prefix=line[:location]+ '"slowo":"'
                centres.append(1+len(text[:offset].encode())+len(prefix.encode())+len(record['slowo'].encode())/2)
            offset+=len(line)
        semantic='\n'.join(pieces)
    tokens=[t.casefold() for t in TOKEN.findall(semantic) if t.isalnum()]
    if not tokens:tokens=TOKEN.findall(semantic)
    n=len(tokens);counts=Counter(tokens);u=len(counts)
    entropy=-sum((v/n)*math.log(v/n) for v in counts.values())/math.log(u) if u>1 else 0.
    turns=[t for t in TURN.split(semantic) if t.strip()]
    longest=max((len(TOKEN.findall(t)) for t in turns),default=n)
    continuity=(1-math.exp(-n/12))*min(1.,longest/max(n,1))
    recurrence=1-u/n
    locality=sum(sorted(counts.values(),reverse=True)[:3])/n
    scores=(2*locality+1-entropy+1-continuity,
            2*continuity+entropy+1-locality-recurrence,
            2*(1-continuity)*entropy+recurrence+1-locality)
    weights=[math.exp(s-max(scores)) for s in scores];total=sum(weights)
    probabilities=[v/total for v in weights]
    if not centres:centres=[1+len(text.encode())/2]
    return dict(kind=KINDS[max(range(3),key=lambda i:scores[i])],
                entropy=entropy,continuity=continuity,recurrence=recurrence,locality=locality,
                probabilities=probabilities,centres=centres,units=n,
                detector='initial_information_structure_heuristic')

def build_field(representation,source,padding,strength):
    if not -1<=strength<=1:raise ValueError('Invalid field coupling')
    profiles=[]
    for row in source.detach().cpu().tolist():
        text=bytes(v-4 for v in row if v>=4).decode('utf-8')
        profiles.append(describe_signal(text))
    if not torch.is_tensor(strength) and strength==0:return representation,profiles
    valid=((source>=4)&~padding).to(representation.dtype)
    values=representation*valid[...,None]
    def spread(window):
        pooled=F.avg_pool1d(values.transpose(1,2),window,stride=1,padding=window//2)
        count=F.avg_pool1d(valid[:,None],window,stride=1,padding=window//2).clamp_min(1e-8)
        return (pooled/count).transpose(1,2)
    local=spread(3);wide=spread(9)
    mean=values.sum(1,keepdim=True)/valid.sum(1,keepdim=True)[...,None].clamp_min(1)
    wave=.5*wide+.5*mean
    position=torch.arange(source.shape[1],device=source.device,dtype=representation.dtype)
    centres=[]
    for profile in profiles:
        width=max(2.,len(position)/(4*max(1,len(profile['centres']))))
        focus=torch.stack([torch.exp(-.5*((position-c)/width).square()) for c in profile['centres']]).amax(0)
        centres.append(focus)
    particle=local*torch.stack(centres)[...,None]
    probabilities=representation.new_tensor([p['probabilities'] for p in profiles])
    hybrid=.5*(particle+wave)
    contextual=sum(probabilities[:,i,None,None]*v for i,v in enumerate((particle,wave,hybrid)))
    field=representation+strength*(contextual-representation)*valid[...,None]
    return field,profiles

class InformationField(torch.nn.Module):
    """A zero-initialized learnable residual; source identity remains available."""
    def __init__(self):
        super().__init__()
        self.gate=torch.nn.Parameter(torch.zeros(()))
        self.last_profiles=[]
        self.last_strength=0.

    def forward(self,representation,source,padding):
        strength=.3*self.gate.tanh()
        field,profiles=build_field(representation,source,padding,strength)
        self.last_profiles=profiles
        self.last_strength=float(strength.detach())
        return field
