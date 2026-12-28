"""Matched counterfactuals: whitespace layout and protected-gradient updates."""
import itertools,json
from pathlib import Path
import torch
from torch.nn import functional as F
from tsi_clean_core import CleanTSI,encode,BOS,EOS,SEP,PAD
from tsi_clean_curriculum import binary_truth
torch.set_num_threads(2);torch.manual_seed(271028)
W=Path(__file__).resolve().parent;R=W/'tsi-binding-repair-20261027-r1'

def make_rows():
    rows=[]
    for mode,ops,values in [('ternary',('BUF',),'TFU'),('binary',('BUF','NOT','AND','OR'),'TF')]:
        for op in ops:
            pairs=[(a,None) for a in values] if op in ('BUF','NOT') else itertools.product(values,repeat=2)
            for a,b in pairs:
                rows.append(dict(op=op,mode=mode,a=a,b=b,text=f'LOGIC {mode} {op} {a}'+(' '+b if b else ''),
                    answer=a if op=='BUF' else binary_truth(op,a,b)))
    return rows
rows=make_rows();old=[r for r in rows if r['op']!='OR'];new=[r for r in rows if r['op']=='OR']
def load(path,layout):
    ck=torch.load(path,map_location='cpu',weights_only=True)
    m=CleanTSI(**{**ck['config'],'logic_layout':layout});m.load_state_dict(ck['weights']);m.eval();return m
@torch.no_grad()
def audit(m):
    out=[]
    for row in rows:
        for fmt,separator in [('plain',' '),('wide','   '),('tabs','\t'),('mixed',' \t '),('lines','\n')]:
            text=separator.join(row['text'].split());answer=m.generate_raw(text,max_tokens=4)
            out.append(dict(op=row['op'],mode=row['mode'],a=row['a'],b=row['b'],format=fmt,
                expected=row['answer'],chosen=answer['text'],correct=answer['text']==row['answer'] and answer['termination']=='model_eos'))
    return dict(correct=sum(r['correct'] for r in out),total=len(out),
        by_operator={op:dict(correct=sum(r['correct'] for r in out if r['op']==op),total=sum(r['op']==op for r in out)) for op in ('BUF','NOT','AND','OR')},outputs=out)
report={}
for layout in (False,True):
    m=load(R/'passed-foundation.pt',layout)
    name='repaired_layout_'+str(layout)
    report[name]=audit(m)
    print(json.dumps(dict(branch=name,correct=report[name]['correct'],total=report[name]['total'],by_operator=report[name]['by_operator'])),flush=True)
    del m

# Same starting checkpoint, canonical layout, data, rate, clipping and 3 steps.
# Only gradient projection and the acceptance guard are omitted.
m=load(W/'tsi-school-separators-and-20261027-r1/passed-foundation.pt',True)
params=list(m.parameters())
def batch(rows):
    ss=[[BOS]+m.source_tokens(r['text'])+[SEP] for r in rows]
    src=torch.full((len(rows),max(map(len,ss))),PAD,dtype=torch.long)
    y=torch.tensor([encode(r['answer'])[0] for r in rows])
    for i,s in enumerate(ss):src[i,:len(s)]=torch.tensor(s)
    return src,torch.stack((torch.full_like(y,BOS),y),1),torch.stack((y,torch.full_like(y,EOS)),1)
old_batch=batch(old);new_batch=batch(new)
def gradient(b):
    src,prefix,target=b;loss=F.cross_entropy(m(src,prefix).transpose(1,2),target)
    gs=torch.autograd.grad(loss,params,allow_unused=True)
    return torch.cat([(torch.zeros_like(p) if g is None else g).reshape(-1) for p,g in zip(params,gs)])
conflicts=[]
for step in range(3):
    go=gradient(old_batch);gn=gradient(new_batch);conflicts.append(float(go@gn))
    g=gn+.2*go;g=g/g.norm().clamp_min(1.)
    with torch.no_grad():
        offset=0
        for p in params:
            n=p.numel();p.sub_(.005*g[offset:offset+n].view_as(p));offset+=n
report['without_protection']=audit(m)
report['without_protection']['gradient_dots']=conflicts
report['experimental_scope']='one matched 3-step run; not a general architecture guarantee'
(R/'causal-ablation.json').write_text(json.dumps(report,ensure_ascii=False,indent=2),encoding='utf-8')
print(json.dumps(dict(branch='without_protection',correct=report['without_protection']['correct'],total=report['without_protection']['total'],by_operator=report['without_protection']['by_operator'],gradient_dots=conflicts)),flush=True)
