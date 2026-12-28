from pathlib import Path
import torch,json
from torch.nn import functional as F
from system import TSISystem
ROOT=Path(__file__).parent;torch.set_num_threads(1);out=ROOT.parents[1]/'outputs/TSI_OPERATORY_KONFLIKT_GRADIENTU_DIAGNOZA.json'
if out.exists():raise RuntimeError('Already diagnosed')
model=TSISystem(ROOT/'artifacts/best/word_operator_control_50.pt').language
for p in model.parameters():p.requires_grad_(False)
for p in model.operator.parameters():p.requires_grad_(True)
features=[];deltas=[];golds=[];
clean=torch.load(ROOT/'artifacts/context_components_clean_training/rows.pt',weights_only=True)['rows'];old=torch.load(ROOT/'artifacts/footer_contrast_training/rows.pt',weights_only=True)['rows'];rows=clean+old
for start in range(0,len(rows),64):
 batch=rows[start:start+64]
 with torch.no_grad():
  o,p,t=model([x['text'] for x in batch]);features.append(None);native=model.context_states['native_operator'];delta=o-native
  # Capture head input via a temporary pre-hook on a second frozen forward.
  capture=[];hook=model.operator.register_forward_pre_hook(lambda m,args:capture.append(args[0].detach()))
  model([x['text'] for x in batch]);hook.remove();features[-1]=capture[0];deltas.append(delta.detach());golds.extend(x['operator'] for x in batch)
x=torch.cat(features);delta=torch.cat(deltas);gold=torch.tensor(golds)
with torch.no_grad():initial=model.operator(x)+delta;pred=initial.argmax(-1);wrong=(pred!=gold)&(torch.arange(len(rows))<len(clean));protected=(pred==gold)
assert wrong.any() and protected.any()
def grad(mask):
 loss=F.cross_entropy(model.operator(x[mask])+delta[mask],gold[mask]);gs=torch.autograd.grad(loss,list(model.operator.parameters()));return torch.cat([g.reshape(-1) for g in gs]),float(loss.detach())
gn,ln=grad(wrong);gp,lp=grad(protected);dot=float(torch.dot(gn,gp));cos=dot/float(gn.norm()*gp.norm());original={k:v.detach().clone() for k,v in model.operator.state_dict().items()};checks=[]
for step in [0.0001,0.001,0.01]:
 cursor=0
 with torch.no_grad():
  for parameter in model.operator.parameters():
   n=parameter.numel();parameter.copy_(original['weight' if parameter.ndim==2 else 'bias']-step*gn[cursor:cursor+n].reshape_as(parameter));cursor+=n
  now=model.operator(x)+delta;newpred=now.argmax(-1);checks.append({'step_size':step,'protected_lost':int(((newpred!=gold)&protected).sum()),'wrong_repaired':int(((newpred==gold)&wrong).sum()),'protected_loss_change':float(F.cross_entropy(now[protected],gold[protected]))-lp})
 model.operator.load_state_dict(original)
out.write_text(json.dumps({'scope':'READONLY TRAIN gradient/tiny virtual directional steps only; weights restored, no checkpoint trained; not proposed optimizer LR or TEST selection','wrong_operator_rows':int(wrong.sum()),'protected_correct_rows':int(protected.sum()),'gradient_dot':dot,'gradient_cosine':cos,'checks':checks},indent=2),encoding='utf-8');print({'wrong':int(wrong.sum()),'protected':int(protected.sum()),'cosine':cos,'checks':checks},flush=True)
