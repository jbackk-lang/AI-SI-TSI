from pathlib import Path
import torch,json,random,hashlib,os,shutil,copy
from system import TSISystem
from word_vector_geometry_core import WordVectorGeometryCore
R=Path(__file__).parent;D=R/'artifacts/vector_capacity_128_256';O=R.parents[1]/'outputs/TSI_WEKTORY_POJEMNOSC_128_256.json'
assert not D.exists();assert shutil.disk_usage(R).free>1800*1024**2;D.mkdir();torch.set_num_threads(1)
parent=R/'artifacts/direct_vector_core_balanced_fifth/step_9000.pt';cp=torch.load(parent,weights_only=True);sha=hashlib.sha256(parent.read_bytes()).hexdigest();source=TSISystem(parent).language;torch.set_rng_state(cp['torch_rng']);random.setstate(cp['python_rng']);large=WordVectorGeometryCore(source.memory,256)
def transfer(dest,key,old):
 if dest.shape==old.shape:dest.copy_(old);return
 if key.startswith('expansion_context.'):
  for gate in range(3):
   rows=slice(gate*256,gate*256+128);sr=slice(gate*128,(gate+1)*128)
   if 'weight_hh' in key:dest[rows]=0;dest[rows,:128]=old[sr]
   else:dest[rows]=old[sr]
 elif key in ['vector_output.weight','expansion_operator.weight','expansion_arguments.weight']:
  dest.zero_();dest[:,:128]=old[:,:128];dest[:,256:384]=old[:,128:256]
 else:raise ValueError(key)
state=large.trainable_state()
with torch.no_grad():
 for key,old in cp['weights'].items():transfer(state[key],key,old)
large.load_trainable_state(state)
g=torch.Generator();g.set_state(cp['generator_rng']);signals=torch.load(cp['operation_signals_path'],weights_only=True);sv=signals['vectors'];names=signals['names']
def batch(gen,n=192):
 k=torch.arange(n)%6;l=torch.randn(n,96,generator=gen);r=torch.randn(n,96,generator=gen);l=l/l.norm(dim=-1,keepdim=True)*(.3+1.7*torch.rand(n,1,generator=gen));r=r/r.norm(dim=-1,keepdim=True)*(.3+1.7*torch.rand(n,1,generator=gen));t=torch.stack([1.5*l,.5*l,l+r,l-r,(l+r)/2,torch.roll(l,1,-1)])[k,torch.arange(n)];return dict(kind=k,left=l,right=r,target=t)
schedule=[batch(g) for _ in range(100)];torch.save(dict(batches=schedule,generator_rng=g.get_state(),parent_sha=sha),D/'schedule.pt');schedule_sha=hashlib.sha256((D/'schedule.pt').read_bytes()).hexdigest()
v=schedule[0]
with torch.no_grad():a=source.operate_vectors(sv[v['kind']],v['left'],v['right']);b=large.operate_vectors(sv[v['kind']],v['left'],v['right'])
diff=float((a-b).abs().max());assert diff<1e-5
report=dict(status='training',initial_max_abs_difference=diff,parent_sha=sha,updates=100,identical_saved_batches=True,optimizer='original moments preserved; expanded oldblocks copied, newblocks momentszero',arms={})
for label,m in [('control128',source),('large256',large)]:
 folder=D/label;folder.mkdir();params=dict(m.named_parameters())
 for name,p in params.items():p.requires_grad_(name in cp['actual_trainable_names'])
 fixed={name:p.detach().clone() for name,p in params.items() if not p.requires_grad};opt=torch.optim.AdamW([params[n] for n in cp['optimizer_param_names']],lr=.001,weight_decay=0);osd=copy.deepcopy(cp['optimizer'])
 if label=='large256':
  for id_,name in zip(osd['param_groups'][0]['params'],cp['optimizer_param_names']):
   for key,value in list(osd['state'][id_].items()):
    if isinstance(value,torch.Tensor) and value.ndim>0 and value.shape!=params[name].shape:
     resized=torch.zeros_like(params[name]);transfer(resized,name,value);osd['state'][id_][key]=resized
 opt.load_state_dict(osd);torch.set_rng_state(cp['torch_rng']);random.setstate(cp['python_rng']);native=sum(p.numel() for name,p in params.items() if not name.startswith('memory.'));torch.save(dict(cp,weights=m.trainable_state(),expansion_width=m.expansion_width,native_parser_parameters=native),folder/'initial.pt')
 for i,row in enumerate(schedule,1):
  assert shutil.disk_usage(D).free>512*1024**2+20*1024**2
  opt.zero_grad();pred=m.operate_vectors(sv[row['kind']],row['left'],row['right']);loss=((pred-row['target']).square().sum(-1)/row['target'].square().sum(-1).clamp_min(1e-6)).mean();assert torch.isfinite(loss);loss.backward();assert all(p.grad is None or torch.isfinite(p.grad).all() for p in params.values());torch.nn.utils.clip_grad_norm_([p for p in params.values() if p.requires_grad],1);opt.step();assert all(torch.isfinite(p).all() for p in params.values());assert all(torch.equal(params[n].detach(),x) for n,x in fixed.items())
  checkpoint=dict(cp,weights=m.trainable_state(),optimizer=opt.state_dict(),expansion_width=m.expansion_width,native_parser_parameters=native,step=9000+i,next_index=i,parent_sha=sha,schedule_sha=schedule_sha,schedule_path=str(D/'schedule.pt'),generator_rng=g.get_state(),last_batch=row,torch_rng=torch.get_rng_state(),python_rng=random.getstate(),scope='Matched128vs256vectorcapacity, sourceoldweightsfrozen; expandedoptimizer oldmomentspreserved; newmomentszero')
  temp=folder/f'step_{9000+i}.tmp';torch.save(checkpoint,temp);os.replace(temp,folder/f'step_{9000+i}.pt')
  if i%25==0:print(json.dumps(dict(arm=label,update=i,loss=float(loss.detach()),protected_unchanged=True)),flush=True)
 report['arms'][label]=dict(native_parser_parameters=native,combined_shared_base_once=native+108725+5363,last_loss=float(loss.detach()));O.write_text(json.dumps(report,indent=2),encoding='utf-8')
held=batch(torch.Generator().manual_seed(629174835),1200);torch.save(held,D/'fresh_test.pt')
for label,path in [('source9000',parent),('control128',D/'control128/step_9100.pt'),('large256',D/'large256/step_9100.pt')]:
 m=TSISystem(path).language
 with torch.no_grad():pred=m.operate_vectors(sv[held['kind']],held['left'],held['right'])
 errors=(pred-held['target']).norm(dim=-1)/held['target'].norm(dim=-1).clamp_min(1e-6);report.setdefault('fresh',{})[label]={op:float(errors[held['kind']==i].mean()) for i,op in enumerate(names)};torch.save(dict(prediction=pred,error=errors),D/(label+'_fresh_predictions.pt'))
report['status']='completed';report['scope']='Fresh numeric vector comparison, notlanguageunderstanding or deployment permission';O.write_text(json.dumps(report,indent=2),encoding='utf-8');print(json.dumps(report),flush=True)
