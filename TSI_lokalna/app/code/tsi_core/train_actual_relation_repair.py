from pathlib import Path
import torch,json,hashlib,random,os,copy
from system import TSISystem
from vector_scale_relation import VectorScaleInvariantRelation
from vector_direction_relation import VectorDirectionRelation
from vector_role_frame import VectorRoleFrame
R=Path(__file__).parent.resolve();O=R.parents[1]/'outputs';D=R/'artifacts/actual_relation_repair';assert not D.exists();D.mkdir();(D/'length').mkdir();(D/'direction').mkdir();torch.set_num_threads(1);cfgbytes=(R/'active_system.json').read_bytes();cfg=json.loads(cfgbytes);sys=TSISystem();core=sys.language;signals=torch.load(Path(cfg['vector_operation_signals']),weights_only=True)['vectors'];lp=R/cfg['relation_checkpoint'];dp=R/cfg['direction_checkpoint'];lc=torch.load(lp,weights_only=True);dc=torch.load(dp,weights_only=True);old=torch.load(lc['old_relation_checkpoint'],weights_only=True);length=VectorScaleInvariantRelation(core,old['weights'],lc['feature_mean'],lc['feature_std']);length.geometry_head.load_state_dict(lc['weights']);direction=VectorDirectionRelation();direction.load_state_dict(dc['weights']);role=VectorRoleFrame();role.load_state_dict(torch.load(R/cfg['role_frame_checkpoint'],weights_only=True)['weights']);role.eval();length.train();direction.train();optL=torch.optim.AdamW(length.geometry_head.parameters(),lr=.001,weight_decay=0);optL.load_state_dict(lc['optimizer']);optD=torch.optim.AdamW(direction.parameters(),lr=.01,weight_decay=0);optD.load_state_dict(dc['optimizer']);torch.set_rng_state(lc['torch_rng']);random.setstate(lc['python_rng']);g=torch.Generator().manual_seed(81273649);protoL=lc['relation_target_vectors'];protoD=dc['relation_target_vectors'];protected={v:hashlib.sha256((R/v).read_bytes()).hexdigest() for k,v in cfg.items() if k.endswith('_checkpoint') and isinstance(v,str) and (R/v).exists()};frozen={k:v.clone() for k,v in core.state_dict().items()};(D/'contract.json').write_text(json.dumps(dict(steps=100,train_seed=81273649,final_seed=96182743,numerical_relative_tolerance=1e-6,train_actual=768,final_actual=384,scope='Fresh actual frozen role/core output distribution plus synthetic nearboundary TRAINcoverage; existingheads only; no diagnostic192 fixturetraining')))
def gold(a,b):
 ln=a.norm(dim=-1);rn=b.norm(dim=-1);diff=(ln-rn)/(ln+rn).clamp_min(1e-24);zero=(ln==0)|(rn==0);cos=(a*b).sum(-1)/(ln*rn).clamp_min(1e-24);l=torch.where(diff.abs()<=1e-6,1,torch.where(diff<0,0,2));d=torch.where(zero,3,torch.where(cos.abs()<=1e-6,1,torch.where(cos>0,0,2)));return l,d,diff,cos
def synth(gen,n,near=False):
 a=torch.randn(n,96,generator=gen);a/=a.norm(dim=-1,keepdim=True);u=torch.randn(n,96,generator=gen);u-=(u*a).sum(-1,keepdim=True)*a;u/=u.norm(dim=-1,keepdim=True);i=torch.arange(n);cos=.1+.9*torch.rand(n,1,generator=gen)
 if near:cos=torch.exp(-11.5+9.2*torch.rand(n,1,generator=gen))
 cos*=torch.where((i%2)[:,None]==0,1.,-1.);cos[i%4==1]=0;b=cos*a+(1-cos.square()).sqrt()*u;norm=.3+torch.rand(n,1,generator=gen);delta=.1+.5*torch.rand(n,1,generator=gen)
 if near:delta=torch.exp(-11.5+9.2*torch.rand(n,1,generator=gen))
 delta*=torch.where((i%3)[:,None]==0,-1.,1.);delta[i%3==1]=0;a*=norm;b*=norm*(1+delta);zero=i%12==3;a[zero&(i%2==0)]=0;b[zero]=0;return a,b
def actual(gen,n):
 a=torch.randn(n,96,generator=gen);b=torch.randn(n,96,generator=gen);a/=a.norm(dim=-1,keepdim=True);b/=b.norm(dim=-1,keepdim=True);kind=torch.arange(n)%6;noise=torch.randn(n,96,generator=gen);ids=torch.tensor([0,1,2]).expand(n,-1)
 with torch.no_grad():
  left,_=role(torch.stack([a,signals[(kind+1)%6],noise],1),ids,torch.zeros(n,dtype=torch.long));right,_=role(torch.stack([b,signals[(kind+2)%6],noise],1),ids,torch.zeros(n,dtype=torch.long));op,_=role(torch.stack([a,signals[kind],noise],1),ids,torch.ones(n,dtype=torch.long));out=core.operate_vectors(op,left,right)
 return out,left,kind
trainA,trainB,kinds=actual(g,768);torch.save(dict(left=trainA,right=trainB,kind=kinds),D/'training_rows.pt');guardA,guardB=synth(g,384);gl,gd,_,_=gold(guardA,guardB)
with torch.no_grad():maskL=(length.relation_vector(guardA,guardB)@protoL.T).argmax(-1)==gl;maskD=(direction(guardA,guardB)@protoD.T).argmax(-1)==gd
accepted=[0,0]
for step in range(1,101):
 ids=torch.randint(768,(96,),generator=g);ra,rb=synth(g,48);na,nb=synth(g,48,True);a=torch.cat([trainA[ids],ra,na]);b=torch.cat([trainB[ids],rb,nb]);yl,yd,_,_=gold(a,b)
 for j,(model,opt,head,proto,y,mask,gy) in enumerate([(length,optL,length.geometry_head,protoL,yl,maskL,gl),(direction,optD,direction,protoD,yd,maskD,gd)]):
  sw=copy.deepcopy(head.state_dict());so=copy.deepcopy(opt.state_dict());opt.zero_grad();v=model.relation_vector(a,b) if j==0 else model(a,b);loss=torch.nn.functional.cross_entropy(10*v@proto.T,y);assert torch.isfinite(loss);loss.backward();assert all(p.grad is None or torch.isfinite(p.grad).all() for p in head.parameters());opt.step()
  with torch.no_grad():gv=model.relation_vector(guardA,guardB) if j==0 else model(guardA,guardB);safe=bool(((gv@proto.T).argmax(-1)[mask]==gy[mask]).all())
  if safe:accepted[j]+=1
  else:head.load_state_dict(sw);opt.load_state_dict(so)
  base=copy.deepcopy(lc if j==0 else dc);base.update(weights=head.state_dict(),optimizer=opt.state_dict(),step=step,next_index=step,torch_rng=torch.get_rng_state(),python_rng=random.getstate(),generator_rng=g.get_state(),last_batch=dict(left=a,right=b,label=y),parent_checkpoint=str(lp if j==0 else dp),parent_sha=hashlib.sha256((lp if j==0 else dp).read_bytes()).hexdigest(),accepted_updates=accepted[j],numerical_relative_tolerance=1e-6);folder=D/('length' if j==0 else 'direction');tmp=folder/f'step_{step}.tmp';torch.save(base,tmp);os.replace(tmp,folder/f'step_{step}.pt')
 assert all(torch.equal(core.state_dict()[k],v) for k,v in frozen.items())
 if step%20==0:print(json.dumps(dict(step=step,accepted_length=accepted[0],accepted_direction=accepted[1])),flush=True)
a,b,k=actual(torch.Generator().manual_seed(96182743),384);yl,yd,diff,cos=gold(a,b);oldL=VectorScaleInvariantRelation(core,old['weights'],lc['feature_mean'],lc['feature_std']);oldL.geometry_head.load_state_dict(lc['weights']);oldD=VectorDirectionRelation();oldD.load_state_dict(dc['weights'])
with torch.no_grad():predL=(length.relation_vector(a,b)@protoL.T).argmax(-1);predD=(direction(a,b)@protoD.T).argmax(-1);baseL=(oldL.relation_vector(a,b)@protoL.T).argmax(-1);baseD=(oldD(a,b)@protoD.T).argmax(-1)
histL=torch.load(R/'artifacts/vector_geometric_relation/fresh_validation.pt',weights_only=True);histD=torch.load(R/'artifacts/vector_direction_relation/fresh_validation.pt',weights_only=True)
with torch.no_grad():hl=(length.relation_vector(histL['left'],histL['right'])@protoL.T).argmax(-1);hd=(direction(histD['left'],histD['right'])@protoD.T).argmax(-1)
assert all(hashlib.sha256((R/p).read_bytes()).hexdigest()==sha for p,sha in protected.items());assert (R/'active_system.json').read_bytes()==cfgbytes;report=dict(status='completed_not_deployed',n=384,length_before=int((baseL==yl).sum()),length_after=int((predL==yl).sum()),direction_before=int((baseD==yd).sum()),direction_after=int((predD==yd).sum()),historical_length_lost=int(((hl!=histL['label'])&(histL['predicted']==histL['label'])).sum()),historical_direction_lost=int(((hd!=histD['label'])&(histD['predicted']==histD['label'])).sum()),accepted_updates=accepted,protected_checkpoints_unchanged=True,numerical_relative_tolerance=1e-6,scope='Independentactualoutputseed, originalhistoricaltests diagnosticretention, no universalboundaryguarantee');(O/'TSI_RELACJE_RZECZYWISTE_NAUKA.json').write_text(json.dumps(report,indent=2));print(json.dumps(report),flush=True)
