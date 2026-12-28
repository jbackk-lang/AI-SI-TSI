"""Matched 32-step full-network training with or without old-lesson gradients."""
import itertools,json,time
from pathlib import Path
import torch
from torch.nn import functional as F
from tsi_clean_core import CleanTSI,encode,BOS,EOS,SEP,PAD
from tsi_clean_curriculum import binary_truth
torch.set_num_threads(2)
W=Path(__file__).resolve().parent;R=W/'tsi-binding-repair-20261027-r1'
ck=torch.load(W/'tsi-school-separators-and-20261027-r1/passed-foundation.pt',map_location='cpu',weights_only=True)
old=[];new=[]
for mode,ops,values in [('ternary',('BUF',),'TFU'),('binary',('BUF','NOT','AND','OR'),'TF')]:
    for op in ops:
        pairs=[(a,None) for a in values] if op in ('BUF','NOT') else itertools.product(values,repeat=2)
        for a,b in pairs:
            row=dict(op=op,text=f'LOGIC {mode} {op} {a}'+(' '+b if b else ''),answer=a if op=='BUF' else binary_truth(op,a,b))
            (new if op=='OR' else old).append(row)
report={};start=time.monotonic()
for label,coefficient in [('with_old_lessons',.2),('new_only',0.)]:
    torch.manual_seed(271028)
    m=CleanTSI(**{**ck['config'],'logic_layout':True});m.load_state_dict(ck['weights']);m.eval()
    params=list(m.parameters())
    def pack(rows):
        ss=[[BOS]+m.source_tokens(r['text'])+[SEP] for r in rows]
        src=torch.full((len(rows),max(map(len,ss))),PAD,dtype=torch.long)
        y=torch.tensor([encode(r['answer'])[0] for r in rows])
        for i,s in enumerate(ss):src[i,:len(s)]=torch.tensor(s)
        return src,torch.stack((torch.full_like(y,BOS),y),1),torch.stack((y,torch.full_like(y,EOS)),1)
    old_batch=pack(old);new_batch=pack(new)
    def logits_loss(batch):
        src,prefix,target=batch;logits=m(src,prefix)
        return logits,target,F.cross_entropy(logits.transpose(1,2),target)
    def gradient(batch):
        _,_,loss=logits_loss(batch)
        gs=torch.autograd.grad(loss,params,allow_unused=True)
        return torch.cat([(torch.zeros_like(p) if g is None else g).reshape(-1) for p,g in zip(params,gs)])
    @torch.no_grad()
    def count(batch):
        logits,target,loss=logits_loss(batch)
        return int((logits.argmax(-1)==target).all(1).sum())
    trajectory=[]
    for step in range(1,33):
        gn=gradient(new_batch)
        g=gn+coefficient*gradient(old_batch) if coefficient else gn
        g=g/g.norm().clamp_min(1.)
        with torch.no_grad():
            offset=0
            for p in params:
                n=p.numel();p.sub_(.005*g[offset:offset+n].view_as(p));offset+=n
        if step%4==0:
            point=dict(step=step,old_correct=count(old_batch),old_total=len(old),new_correct=count(new_batch),new_total=len(new))
            trajectory.append(point)
            print(json.dumps(dict(branch=label,**point,seconds=round(time.monotonic()-start,1))),flush=True)
    output=[]
    for row in old+new:
        for sep in (' ','   ','\t','\n',' \t '):
            text=sep.join(row['text'].split());reply=m.generate_raw(text,max_tokens=4)
            output.append(dict(op=row['op'],input=text,expected=row['answer'],chosen=reply['text'],correct=reply['text']==row['answer'] and reply['termination']=='model_eos'))
    report[label]=dict(trajectory=trajectory,correct=sum(r['correct'] for r in output),total=len(output),outputs=output)
    del m,params
    (R/'rehearsal-ablation.json').write_text(json.dumps(report,ensure_ascii=False,indent=2),encoding='utf-8')
print(json.dumps({k:{n:v[n] for n in ('correct','total')} for k,v in report.items()}),flush=True)
