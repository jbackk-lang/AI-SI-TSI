from pathlib import Path
import json,torch
from torch.nn import functional as F
from system import TSISystem
ROOT=Path(__file__).parent;torch.set_num_threads(1);OUT=ROOT.parents[1]/'outputs/TSI_KONTEKST_NOWE_STARE_GRADIENT.json'
if OUT.exists():raise RuntimeError('Existing diagnostic; do not duplicate')
source=ROOT/'artifacts/best/word_operator_control_50.pt'
model=TSISystem(source).language
for p in model.parameters():p.requires_grad_(False)
oldpools={g:torch.load(ROOT/'artifacts'/p/'rows.pt',weights_only=True)['rows'] for g,p in [('clean','context_components_clean_training'),('footer','footer_contrast_training')]}
new=torch.load(ROOT/'artifacts/natural_long_fit_probe/fixed_data.pt',weights_only=True)['training']
def targets(rows,tokens):
 vals=[]
 for r,t in zip(rows,tokens):
  ids=[]
  for a,b in [r['spans'][:2],r['spans'][2:]]:
   matches=[i for i,(_,x,y) in enumerate(t) if x==a and y==b+1];assert len(matches)==1;ids.append(matches[0])
  vals.append(ids)
 gold=torch.tensor([r['operator'] for r in rows]);args=torch.tensor(vals);mask=torch.ones_like(args,dtype=torch.bool);mask[(gold==0)|(gold==6),1]=False
 return gold,args,mask
protected={}
with torch.no_grad():
 for name,rows in oldpools.items():
  keep=[]
  for begin in range(0,len(rows),64):
   batch=rows[begin:begin+64];o,p,t=model([r['text'] for r in batch]);g,a,m=targets(batch,t)
   correct=(o.argmax(-1)==g)&(((p.argmax(-1)==a)|~m).all(-1));keep.extend(r for r,c in zip(batch,correct.tolist()) if c)
  protected[name]=keep
for p in model.context.parameters():p.requires_grad_(True)
params=list(model.context.parameters());size=sum(p.numel() for p in params)
def grad(rows):
 total=torch.zeros(size);loss_sum=0.;correct=0
 for begin in range(0,len(rows),64):
  batch=rows[begin:begin+64];o,p,t=model([r['text'] for r in batch]);g,a,m=targets(batch,t)
  losses=F.cross_entropy(o,g,reduction='none')+(F.cross_entropy(p.transpose(1,2),a,reduction='none')*m).sum(-1)/m.sum(-1)
  loss=losses.sum();gs=torch.autograd.grad(loss,params);flat=torch.cat([x.reshape(-1) for x in gs]);assert torch.isfinite(flat).all();total+=flat.detach();loss_sum+=float(loss.detach());correct+=int(((o.argmax(-1)==g)&(((p.argmax(-1)==a)|~m).all(-1))).sum())
 return total,dict(n=len(rows),exact=correct,mean_loss=loss_sum/len(rows))
def relation(a,b):return dict(cosine=float(F.cosine_similarity(a,b,dim=0)),dot=float(a@b),norm_new=float(a.norm()),norm_old=float(b.norm()))
checks=[]
for step in [0,10,20,30]:
 cp=torch.load(source if step==0 else ROOT/'artifacts/natural_long_fit_probe/context_only'/f'step_{step}.pt',weights_only=True);model.load_trainable_state(cp['weights']);before={k:v.clone() for k,v in model.state_dict().items()}
 gn,newmetrics=grad(new);gc,cm=grad(protected['clean']);gf,fm=grad(protected['footer'])
 checks.append(dict(micro_step=step,new=newmetrics,source_correct_clean=cm,source_correct_footer=fm,new_vs_clean=relation(gn,gc),new_vs_footer=relation(gn,gf),new_vs_allold=relation(gn,gc+gf)))
 assert all(torch.equal(v,before[k]) for k,v in model.state_dict().items())
 print(step,checks[-1]['new_vs_clean']['cosine'],checks[-1]['new_vs_allold']['cosine'],flush=True)
OUT.write_text(json.dumps(dict(scope='Readonly TRAIN gradient trajectory along NEVERDEPLOY microstates. Protected mask fixed from SOURCE correct operator+requiredargs only; no TEST labels/optimizer/updates. Local directional evidence, not guaranteed transfer.',checks=checks),ensure_ascii=False,indent=2),encoding='utf-8')
