"""Measure supervision/retention gradient balance on the current weights."""
import json
from pathlib import Path
import torch
from torch.nn import functional as F
from tsi_clean_core import CleanTSI,BOS,EOS,SEP,PAD,encode
from tsi_learning_lineage import training_head
from tsi_stage_gate import foundation_cases

W=Path(__file__).resolve().parent;torch.set_num_threads(2)
parent,head=training_head(W);cp=torch.load(parent,map_location='cpu',weights_only=True)
model=CleanTSI(**cp['config']);model.load_state_dict(cp['weights']);model.eval()
rows=json.loads((W/'data/two_teachers_20261028.json').read_text(encoding='utf-8'))['train']
def pack(rows):
    ss=[[BOS]+model.source_tokens(r['text'],enrich_lexicon=False)+[SEP] for r in rows]
    aa=[encode(r['answer'])+[EOS] for r in rows]
    s=torch.full((len(ss),max(map(len,ss))),PAD,dtype=torch.long)
    p=torch.full((len(aa),max(map(len,aa))),PAD,dtype=torch.long);t=torch.full_like(p,-100)
    for i,(x,y) in enumerate(zip(ss,aa)):
        s[i,:len(x)]=torch.tensor(x);p[i,:len(y)]=torch.tensor([BOS]+y[:-1]);t[i,:len(y)]=torch.tensor(y)
    return s,p,t
def loss(batch,mode):
    s,p,t=batch;l=model(s,p)
    if mode=='logic':
        g=l.gather(-1,t.clamp_min(0)[...,None]).squeeze(-1);o=l.clone();o.scatter_(-1,t.clamp_min(0)[...,None],-torch.inf)
        return F.softplus(1-(g-o.amax(-1))[t!=-100].min())
    v=F.cross_entropy(l.transpose(1,2),t,ignore_index=-100,reduction='none')
    r=v.sum(1)/(t!=-100).sum(1)+F.cross_entropy(l[:,0],t[:,0],reduction='none')
    math=[i for i,x in enumerate(rows) if x['task']=='operator'];lang=[i for i,x in enumerate(rows) if x['task']=='lemma']
    return .35*r[math].mean()+.65*r[lang].mean()
params=list(model.parameters());norms={};gradients={}
for mode,batch in [('lesson',pack(rows)),('logic',pack([dict(text=q,answer=a) for q,a in foundation_cases().items()]))]:
    value=loss(batch,mode);g=torch.autograd.grad(value,params,allow_unused=True)
    gradients[mode]=torch.cat([(torch.zeros_like(p) if x is None else x).reshape(-1) for p,x in zip(params,g)])
    norms[mode]=dict(loss=float(value.detach()),gradient_norm=float(gradients[mode].norm()))
a,b=gradients['lesson'],gradients['logic']
result=dict(checkpoint=head,objectives=norms,logic_to_lesson_norm_ratio=float(b.norm()/a.norm()),
            gradient_cosine=float(F.cosine_similarity(a,b,dim=0)),weights_changed=False,
            note='Lesson objective excludes counting rehearsal to isolate the two measured components.')
(W/'AUDYT_ROWNOWAGI_TRENINGU_TSI_20261028.json').write_text(json.dumps(result,indent=2),encoding='utf-8')
print(json.dumps(result),flush=True)
