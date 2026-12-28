from pathlib import Path
import json,random,hashlib,torch
from torch.nn import functional as F
from system import TSISystem
ROOT=Path(__file__).parent;STORE=ROOT/'artifacts/context_gradient_projection';OUT=ROOT.parents[1]/'outputs/TSI_KONTEKST_PROJEKCJA_POROWNANIE.json'
if STORE.exists() or OUT.exists():raise RuntimeError('Existing comparison; inspect before duplicate')
STORE.mkdir();torch.set_num_threads(1);torch.manual_seed(613928);random.seed(613928)
source=ROOT/'artifacts/best/word_operator_control_50.pt';sha=hashlib.sha256(source.read_bytes()).hexdigest();sourcecp=torch.load(source,weights_only=True)
data=torch.load(ROOT/'artifacts/natural_long_fit_probe/fixed_data.pt',weights_only=True);new=data['training'];held=data['held']
model=TSISystem(source).language
def targets(rows,tokens):
 vals=[]
 for r,t in zip(rows,tokens):
  ids=[]
  for a,b in [r['spans'][:2],r['spans'][2:]]:
   matches=[i for i,(_,x,y) in enumerate(t) if x==a and y==b+1];assert len(matches)==1;ids.append(matches[0])
  vals.append(ids)
 gold=torch.tensor([r['operator'] for r in rows]);args=torch.tensor(vals);mask=torch.ones_like(args,dtype=torch.bool);mask[(gold==0)|(gold==6),1]=False
 return gold,args,mask
def flags(model,rows):
 out=[]
 with torch.no_grad():
  for begin in range(0,len(rows),64):
   batch=rows[begin:begin+64];o,p,t=model([r['text'] for r in batch]);g,a,m=targets(batch,t);out.extend(((o.argmax(-1)==g)&(((p.argmax(-1)==a)|~m).all(-1))).tolist())
 return out
old={}
for group,path in [('clean','context_components_clean_training'),('footer','footer_contrast_training')]:
 rows=torch.load(ROOT/'artifacts'/path/'rows.pt',weights_only=True)['rows'];old[group]=[r for r,c in zip(rows,flags(model,rows)) if c]
schedule=[{k:random.sample(v,32) for k,v in old.items()} for _ in range(20)]
torch.save(dict(new_training=new,held_names=held,old_protected=old,batches=schedule,source_sha=sha),STORE/'schedule.pt')
names={r['text'][a:b+1] for r in new+sum(list(old.values()),[]) for a,b in [r['spans'][:2],r['spans'][2:]]}
(STORE/'training_names_seen.json').write_text(json.dumps(sorted(names)),encoding='utf-8')
baseline={k:flags(model,rows) for k,rows in dict(new=new,held_names=held,**old).items()}
initial_rng=torch.get_rng_state();initial_python=random.getstate()
def evaluate(model):
 result={}
 for group,rows in dict(new=new,held_names=held,**old).items():
  now=flags(model,rows);base=baseline[group]
  result[group]=dict(n=len(rows),exact=sum(now),lost=sum(b and not c for b,c in zip(base,now)),gained=sum(not b and c for b,c in zip(base,now)))
 return result
def project(g,oldgrads):
 normals=[x.double()/x.double().norm() for x in oldgrads if float(x.norm())>1e-12]
 if not normals:return g,False
 n=torch.stack(normals);v=g.double();candidates=[torch.zeros_like(v)]
 if bool((n@v>=-1e-9).all()):candidates.append(v)
 for i in range(len(normals)):
  dot=n[i]@v;w=v-dot*n[i]
  if dot<0 and bool((n@w>=-1e-9).all()):candidates.append(w)
 if len(normals)==2:
  gram=n@n.T
  if abs(float(torch.linalg.det(gram)))>1e-12:
   lam=torch.linalg.solve(gram,-n@v);w=v+n.T@lam
   if bool((lam>=-1e-9).all()) and bool((n@w>=-1e-8).all()):candidates.append(w)
 best=min(candidates,key=lambda x:float((x-v).square().sum()))
 return best.float(),float((best-v).norm())>1e-8
report=dict(scope='Controlled TRAIN comparison only, local first-order loss protection NOT zero-regression guarantee. No new inference module, no test gold, no deployment.',source_sha=sha,arms={})
for arm in ['plain','projected']:
 model=TSISystem(source).language
 for p in model.parameters():p.requires_grad_(False)
 for p in model.context.parameters():p.requires_grad_(True)
 params=list(model.context.parameters());frozen={k:v.clone() for k,v in model.state_dict().items() if not k.startswith('context.')}
 opt=torch.optim.SGD(params,lr=.01,momentum=0.,weight_decay=0.)
 torch.set_rng_state(initial_rng);random.setstate(initial_python);dest=STORE/arm;dest.mkdir();checks=[dict(step=0,metrics=evaluate(model))]
 def grad(rows):
  o,p,t=model([r['text'] for r in rows]);g,a,m=targets(rows,t)
  loss=F.cross_entropy(o,g)+F.cross_entropy(p.reshape(-1,p.shape[-1])[m.reshape(-1)],a.reshape(-1)[m.reshape(-1)])
  gs=torch.autograd.grad(loss,params);flat=torch.cat([x.reshape(-1) for x in gs]);assert torch.isfinite(flat).all()
  return flat,float(loss.detach())
 for step,batch in enumerate(schedule,1):
  opt.zero_grad();gn,ln=grad(new);gc,lc=grad(batch['clean']);gf,lf=grad(batch['footer'])
  proposed=gn+.5*gc+.5*gf;direction,changed=project(proposed,[gc,gf]) if arm=='projected' else (proposed,False)
  norm=float(direction.norm());direction=direction/max(1.,norm)
  dots=[float(direction.double()@x.double()) for x in [gc,gf]]
  if arm=='projected':assert all(x>=-1e-6 for x in dots)
  cursor=0
  for p in params:n=p.numel();p.grad=direction[cursor:cursor+n].reshape_as(p).clone();cursor+=n
  opt.step();assert all(torch.isfinite(p).all() for p in model.parameters());assert all(torch.equal(model.state_dict()[k],v) for k,v in frozen.items())
  path=dest/f'step_{step}.pt';tmp=path.with_suffix('.tmp')
  torch.save(dict(model_kind='word_lexical_attention',weights=model.trainable_state(),optimizer=opt.state_dict(),rng=random.getstate(),torch_rng=torch.get_rng_state(),step=step,next_index=step,base_sha=sourcecp['base_sha'],source_sha=sha,last_batch=dict(new=new,**batch),schedule_file=str(STORE/'schedule.pt'),trainable_arm='context_only',optimizer_initialization='fresh SGD BOTH no momentum/preconditioning, source optimizer archived',projected=changed,protected_gradient_dots=dots,proposal_norm=float(proposed.norm()),final_direction_norm=float(direction.norm()),losses=dict(new=ln,clean=lc,footer=lf),noncontext_bitwise_unchanged=True),tmp);tmp.replace(path)
  if step%10==0:checks.append(dict(step=step,metrics=evaluate(model),projection_active=changed,protected_gradient_dots=dots));print(arm,step,checks[-1]['metrics'],flush=True)
 report['arms'][arm]=dict(checks=checks)
 OUT.write_text(json.dumps(report,ensure_ascii=False,indent=2),encoding='utf-8')
assert hashlib.sha256(source.read_bytes()).hexdigest()==sha
