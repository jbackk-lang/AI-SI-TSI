from pathlib import Path
import json,torch
from torch.nn import functional as F
from system import TSISystem
ROOT=Path(__file__).parent;torch.set_num_threads(1);OUT=ROOT.parents[1]/'outputs/TSI_KONTEKST_SPOJNOSC_GRADIENT.json'
if OUT.exists():raise RuntimeError('Completed report exists')
rows=torch.load(ROOT/'artifacts/context_components_clean_training/rows.pt',weights_only=True)['rows']
plain={r['pair_id']:r for r in rows if r['group']=='plain'}
model=TSISystem(ROOT/'artifacts/best/word_operator_control_50.pt').language
for p in model.parameters():p.requires_grad_(False)
snapshot={k:v.clone() for k,v in model.state_dict().items()}
reference={}
with torch.no_grad():
 items=list(plain.values())
 for start in range(0,len(items),64):
  batch=items[start:start+64];_,_,tokens=model([r['text'] for r in batch]);h=model.context_states['sequence']
  for j,r in enumerate(batch):reference[r['pair_id']]=h[j,:len(tokens[j])].clone()
for p in model.context.parameters():p.requires_grad_(True)
params=list(model.context.parameters());size=sum(p.numel() for p in params)
grads={k:torch.zeros(size) for k in ['consistency','wrong_task','protected_task']};counts={k:0 for k in grads};losses={k:0. for k in grads}
def add(name,loss,n):
 if not n:return
 g=torch.autograd.grad(loss,params,retain_graph=True)
 flat=torch.cat([x.reshape(-1) for x in g]);assert torch.isfinite(flat).all()
 grads[name]+=flat.detach();counts[name]+=n;losses[name]+=float(loss.detach())
for start in range(0,len(rows),64):
 batch=rows[start:start+64];o,p,t=model([r['text'] for r in batch]);h=model.context_states['sequence'];gold=torch.tensor([r['operator'] for r in batch]);targets=[]
 consistency=[]
 for j,r in enumerate(batch):
  ids=[]
  for a,b in [r['spans'][:2],r['spans'][2:]]:
   match=[i for i,(_,x,y) in enumerate(t[j]) if x==a and y==b+1];assert len(match)==1;ids.append(match[0])
  targets.append(ids)
  if r['group']!='plain':
   body=plain[r['pair_id']]['text'];a=r['text'].index(body);b=a+len(body);which=[i for i,(_,x,y) in enumerate(t[j]) if x>=a and y<=b]
   now=h[j,which];ref=reference[r['pair_id']];assert now.shape==ref.shape
   consistency.append(F.mse_loss(now,ref))
 args=torch.tensor(targets);mask=torch.ones_like(args,dtype=torch.bool);mask[(gold==0)|(gold==6),1]=False
 correct=(o.argmax(-1)==gold)&(((p.argmax(-1)==args)|~mask).all(-1))
 task=F.cross_entropy(o,gold,reduction='none')
 argloss=F.cross_entropy(p.transpose(1,2),args,reduction='none');task=task+(argloss*mask).sum(-1)/mask.sum(-1)
 if consistency:add('consistency',torch.stack(consistency).sum(),len(consistency))
 for name,selected in [('wrong_task',~correct),('protected_task',correct)]:
  if selected.any():add(name,task[selected].sum(),int(selected.sum()))
def compare(a,b):
 ga=grads[a];gb=grads[b];return dict(dot=float(ga@gb),cosine=float(F.cosine_similarity(ga,gb,dim=0)),norm_a=float(ga.norm()),norm_b=float(gb.norm()))
assert all(torch.equal(v,snapshot[k]) for k,v in model.state_dict().items())
report=dict(scope='TRAIN-only readonly context-gradient diagnosis. No optimizer/update, no test gold. MSE targets frozen source plain word states, paired body boundaries from saved TRAINrendering only. Gradient alignment is local evidence, not transfer or safety guarantee.',context_parameters=size,counts=counts,mean_losses={k:losses[k]/max(1,counts[k]) for k in counts},consistency_vs_wrong=compare('consistency','wrong_task'),consistency_vs_protected=compare('consistency','protected_task'),parser_bitwise_unchanged=True)
OUT.write_text(json.dumps(report,ensure_ascii=False,indent=2),encoding='utf-8');print(json.dumps(report),flush=True)
