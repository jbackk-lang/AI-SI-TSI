from pathlib import Path
import torch,json,random,hashlib,os,shutil
from dataclasses import asdict
from system import TSISystem
from vector_growth import GrowthPolicy,grow_model
R=Path(__file__).parent;D=R/'artifacts/vector_relations_growth';O=R.parents[1]/'outputs/TSI_WEKTORY_RELACJE_ROZROST.json';assert not D.exists();assert shutil.disk_usage(R).free>3*1024**3;D.mkdir();torch.set_num_threads(1)
parent=R/'artifacts/direct_vector_core_large256_followup/step_10650.pt';cp=torch.load(parent,weights_only=True);m=TSISystem(parent).language;param_names=cp['optimizer_param_names'];params=dict(m.named_parameters())
for n,p in params.items():p.requires_grad_(n in cp['actual_trainable_names'])
opt=torch.optim.AdamW([params[n] for n in param_names],lr=.001,weight_decay=0);opt.load_state_dict(cp['optimizer']);torch.set_rng_state(cp['torch_rng']);random.setstate(cp['python_rng']);g=torch.Generator();g.set_state(cp['generator_rng']);protected={k:v.detach().clone() for k,v in m.state_dict().items() if not k.startswith(('expansion_context.','vector_output.','expansion_operator.','expansion_arguments.'))};source_sha=hashlib.sha256(parent.read_bytes()).hexdigest()
signals=torch.load(cp['operation_signals_path'],weights_only=True);oldsignals=signals['vectors'][:6];newsignals=torch.randn(2,96,generator=g)
for i in range(2):
 for v in list(oldsignals)+list(newsignals[:i]):newsignals[i]-=(newsignals[i]@v)*v
 newsignals[i]/=newsignals[i].norm()
sv=torch.cat([oldsignals,newsignals]);names=signals['names'][:6]+['select_longer','select_shorter'];signalpath=D/'operation_signals.pt';torch.save(dict(vectors=sv,names=names,scope='Neuraltaskvector identifiers; length-selection algebra ONLYTRAIN/testlabels, no inference selector'),signalpath)
def batch(gen,n=192,relation=True):
 k=torch.cat([torch.arange(n*2//3)%6,6+torch.arange(n-n*2//3)%2]) if relation else torch.arange(n)%8
 l=torch.randn(n,96,generator=gen);r=torch.randn(n,96,generator=gen);l=l/l.norm(dim=-1,keepdim=True)*(.3+1.7*torch.rand(n,1,generator=gen));r=r/r.norm(dim=-1,keepdim=True)*(.3+1.7*torch.rand(n,1,generator=gen));long=torch.where((l.norm(dim=-1)>=r.norm(dim=-1))[:,None],l,r);short=torch.where((l.norm(dim=-1)<r.norm(dim=-1))[:,None],l,r);targets=torch.stack([1.5*l,.5*l,l+r,l-r,(l+r)/2,torch.roll(l,1,-1),long,short])[k,torch.arange(n)];return dict(kind=k,left=l,right=r,target=targets)
def error(row):
 p=m.operate_vectors(sv[row['kind']],row['left'],row['right']);return (p-row['target']).square().sum(-1)/row['target'].square().sum(-1).clamp_min(1e-6)
anchor=cp['last_batch'];torch.save(anchor,D/'old_train_anchor.pt')
with torch.no_grad():base=float(error(anchor).mean())
policy=GrowthPolicy();events=[];checks=[];trainrows=[]
for step in range(10651,10751):
 assert shutil.disk_usage(D).free>512*1024**2+30*1024**2
 row=batch(g);trainrows.append(row);opt.zero_grad();loss=error(row).mean();assert torch.isfinite(loss);loss.backward();assert all(p.grad is None or torch.isfinite(p.grad).all() for p in m.parameters());torch.nn.utils.clip_grad_norm_([p for p in m.parameters() if p.requires_grad],1);opt.step();assert all(torch.isfinite(p).all() for p in m.parameters());assert all(torch.equal(m.state_dict()[k],v) for k,v in protected.items());assert all(torch.count_nonzero(v)==0 for k,v in m.state_dict().items() if k.startswith(('expansion_operator.','expansion_arguments.')))
 if (step-10650)%20==0:
  rel={key:value[row['kind']>=6] for key,value in row.items()};oldloss=error(anchor).mean();newloss=error(rel).mean();weight=m.expansion_context.weight_ih_l0;ga=torch.autograd.grad(oldloss,weight)[0];gb=torch.autograd.grad(newloss,weight)[0];h=m.expansion_width;ga=ga.reshape(3,h,96).permute(1,0,2).reshape(h,-1);gb=gb.reshape(3,h,96).permute(1,0,2).reshape(h,-1);cos=torch.nn.functional.cosine_similarity(ga,gb,dim=-1);conflict=float((cos<-.1).float().mean());decision=policy.observe(h,float(newloss.detach()),float(oldloss.detach())/base,conflict);check=dict(step=step,width=h,old_training_loss=float(oldloss.detach()),new_training_loss=float(newloss.detach()),gradient_conflict_fraction=conflict,decision=decision);checks.append(check)
  if decision['grow']:
   ids=torch.argsort(cos)[:decision['next_width']-h].tolist()
   with torch.no_grad():before=m.operate_vectors(sv[row['kind']],row['left'],row['right'])
   m,opt=grow_model(m,opt,param_names,decision['next_width'],ids)
   with torch.no_grad():delta=float((before-m.operate_vectors(sv[row['kind']],row['left'],row['right'])).abs().max())
   assert delta<1e-5;events.append(dict(step=step,from_width=h,to_width=m.expansion_width,birth_indices=ids,transfer_maxdiff=delta,trigger='Persistent TRAIN per-unit gradient conflict with interference/stall; no testsignals'))
  print(json.dumps(check),flush=True)
 native=sum(p.numel() for n,p in m.named_parameters() if not n.startswith('memory.'));checkpoint=dict(cp,weights=m.trainable_state(),optimizer=opt.state_dict(),expansion_width=m.expansion_width,native_parser_parameters=native,step=step,next_index=step-10650,parent_sha=source_sha,operation_signals_path=str(signalpath),last_batch=row,torch_rng=torch.get_rng_state(),python_rng=random.getstate(),generator_rng=g.get_state(),growth_policy=asdict(policy),growth_events=events,old_train_anchor_path=str(D/'old_train_anchor.pt'),old_train_anchor_initial_loss=base,scope='Vectorrelations learning2/3oldreplay1/3newnormrelations; growthtrainingconflict3windows20, +32 cap384; protectedknowledge/textfrozen; no testgold/inference rules')
 tmp=D/f'step_{step}.tmp';torch.save(checkpoint,tmp);os.replace(tmp,D/f'step_{step}.pt')
 if (step-10650)%20==0:O.write_text(json.dumps(dict(status='training',checks=checks,growth_events=events),indent=2),encoding='utf-8')
torch.save(trainrows,D/'training_rows.pt');held=batch(torch.Generator().manual_seed(729163845),800,False)
with torch.no_grad():p=m.operate_vectors(sv[held['kind']],held['left'],held['right']);e=(p-held['target']).norm(dim=-1)/held['target'].norm(dim=-1).clamp_min(1e-6)
results={name:dict(n=int((held['kind']==i).sum()),mean_relative_error=float(e[held['kind']==i].mean())) for i,name in enumerate(names)};torch.save(dict(**held,prediction=p,relative_error=e),D/'fresh_validation.pt');O.write_text(json.dumps(dict(status='completed',checks=checks,growth_events=events,results=results,final_width=m.expansion_width,native_parser_parameters=native,scope='New approximatevectorrelations not languageunderstanding; candidateonly no autoactivation'),indent=2),encoding='utf-8');print(json.dumps(dict(status='completed',events=events,results=results)),flush=True)
