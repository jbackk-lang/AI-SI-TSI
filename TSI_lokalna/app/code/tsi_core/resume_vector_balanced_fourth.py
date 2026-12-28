from pathlib import Path
import torch,json,random,hashlib,os,shutil
from system import TSISystem
ROOT=Path(__file__).parent;STORE=ROOT/'artifacts/direct_vector_core_balanced_fourth';OUT=ROOT.parents[1]/'outputs/TSI_RDZEN_WEKTOROWY_ROWNY_REPLAY_4.json'
assert STORE.exists() and OUT.exists();assert not (STORE/'step_6340.pt').exists();assert not any(STORE.glob('step_7*.pt'))
torch.set_num_threads(1);parent=STORE/'step_6339.pt';cp=torch.load(parent,weights_only=True);m=TSISystem(parent).language
assert cp['step']==6339 and cp['next_index']==339
assert all(torch.isfinite(v).all() for v in cp['weights'].values())
assert all(torch.count_nonzero(v)==0 for k,v in cp['weights'].items() if k.startswith(('expansion_operator.','expansion_arguments.')))
assert shutil.disk_usage(STORE).free > (8000-6339)*parent.stat().st_size+1024**3
if (STORE/'step_6340.tmp').exists():os.replace(STORE/'step_6340.tmp',STORE/'failed_step_6340_incomplete.preserved')
for n,v in m.named_parameters():v.requires_grad_(n in cp['actual_trainable_names'])
params=dict(m.named_parameters());opt=torch.optim.AdamW([params[n] for n in cp['optimizer_param_names']],lr=.001,weight_decay=0);opt.load_state_dict(cp['optimizer']);torch.set_rng_state(cp['torch_rng']);random.setstate(cp['python_rng']);train_gen=torch.Generator();train_gen.set_state(cp['generator_rng']);fixed={n:v.detach().clone() for n,v in m.named_parameters() if not v.requires_grad}
signals=torch.load(cp['operation_signals_path'],weights_only=True);operation_vectors=signals['vectors'];names=signals['names'];source=ROOT/'artifacts/best/word_context_large_lossless_rollback_0.pt';assert hashlib.sha256(source.read_bytes()).hexdigest()==cp['source_sha']
def batch(generator,n=192,focus=True):
 kind=torch.arange(n)%6
 left=torch.randn(n,96,generator=generator);right=torch.randn(n,96,generator=generator);left=left/left.norm(dim=-1,keepdim=True).clamp_min(1e-6)*(.3+1.7*torch.rand(n,1,generator=generator));right=right/right.norm(dim=-1,keepdim=True).clamp_min(1e-6)*(.3+1.7*torch.rand(n,1,generator=generator));target=torch.empty_like(left)
 for i in range(6):
  mask=kind==i
  if i==0:target[mask]=1.5*left[mask]
  elif i==1:target[mask]=.5*left[mask]
  elif i==2:target[mask]=left[mask]+right[mask]
  elif i==3:target[mask]=left[mask]-right[mask]
  elif i==4:target[mask]=(left[mask]+right[mask])/2
  else:target[mask]=torch.roll(left[mask],shifts=1,dims=-1)
 return kind,left,right,target
checks=json.loads(OUT.read_text(encoding="utf-8"))["checks"]
for step in range(6340,8001):
 assert not (STORE/f'step_{step}.pt').exists()
 assert shutil.disk_usage(STORE).free > 512*1024**2+2*parent.stat().st_size, 'Safe storage reserve reached; resume latestcomplete checkpoint'
 kind,left,right,target=batch(train_gen);opt.zero_grad();pred=m.operate_vectors(operation_vectors[kind],left,right);loss=((pred-target).square().sum(-1)/target.square().sum(-1).clamp_min(1e-6)).mean();assert torch.isfinite(loss);loss.backward();assert all(v.grad is None or torch.isfinite(v.grad).all() for v in m.parameters());torch.nn.utils.clip_grad_norm_([v for v in m.parameters() if v.requires_grad],1);opt.step();assert all(torch.isfinite(v).all() for v in m.parameters());assert all(torch.equal(v.detach(),fixed[n]) for n,v in m.named_parameters() if n in fixed)
 state=dict(cp,weights=m.trainable_state(),optimizer=opt.state_dict(),step=step,next_index=step-6000,torch_rng=torch.get_rng_state(),python_rng=random.getstate(),generator_rng=train_gen.get_state(),last_batch=dict(kind=kind,left=left,right=right,target=target),parent_sha=hashlib.sha256(parent.read_bytes()).hexdigest(),scope='Direct vector continuation FULLoptimizer/RNG preserved, sameLR.001/objective;Equal six operations replay after focused stage caused other-operation drift; source text headsZERO/frozen; no word/sentence training')
 tmp=STORE/f'step_{step}.tmp';torch.save(state,tmp);os.replace(tmp,STORE/f'step_{step}.pt')
 if step%100==0:
  entry=dict(step=step,relative_squared_error=float(loss.detach()),frozen_unchanged=True);checks.append(entry);print(json.dumps(entry),flush=True);OUT.write_text(json.dumps(dict(status='training',checks=checks),indent=2),encoding='utf-8')
def evaluate(kind,left,right,target):
 with torch.no_grad():p=m.operate_vectors(operation_vectors[kind],left,right)
 result={}
 for i,name in enumerate(names):
  mask=kind==i;relative=(p[mask]-target[mask]).norm(dim=-1)/target[mask].norm(dim=-1).clamp_min(1e-6);result[name]=dict(n=int(mask.sum()),relative_error_mean=float(relative.mean()),relative_error_max=float(relative.max()),direction_cosine_mean=float(torch.nn.functional.cosine_similarity(p[mask],target[mask],dim=-1).mean()),output_to_left_length_ratio_mean=float((p[mask].norm(dim=-1)/left[mask].norm(dim=-1).clamp_min(1e-6)).mean()))
 return result,p
fresh_gen=torch.Generator().manual_seed(471829365);kind,left,right,target=batch(fresh_gen,1200,False);fresh,p=evaluate(kind,left,right,target);torch.save(dict(kind=kind,left=left,right=right,target=target,prediction=p),STORE/'independent_vector_test.pt')
previous=torch.load(ROOT/'artifacts/direct_vector_core_balanced_third/independent_vector_test.pt',weights_only=True);retention,_=evaluate(previous['kind'],previous['left'],previous['right'],previous['target']);old=json.loads((ROOT.parents[1]/'outputs/TSI_RDZEN_WEKTOROWY_ROWNY_REPLAY_3.json').read_text(encoding='utf-8'))['fresh']
comparison={name:dict(previous_mean_error=old[name]['relative_error_mean'],new_mean_error=retention[name]['relative_error_mean']) for name in names};assert hashlib.sha256(source.read_bytes()).hexdigest()==cp['source_sha']
OUT.write_text(json.dumps(dict(status='completed',checks=checks,fresh=fresh,retention=retention,comparison=comparison,source_checkpoint_unchanged=True,old_weights_unchanged=True,scope='ApproximateNNvectortransforms only, notsemanticlanguage understanding; no inference mathsolver',native_parser_parameters=cp['native_parser_parameters']),indent=2),encoding='utf-8');print(json.dumps(dict(status='completed',fresh=fresh,comparison=comparison)),flush=True)
