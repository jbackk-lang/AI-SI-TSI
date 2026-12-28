from pathlib import Path
import torch,json,hashlib,random,os,copy
from system import TSISystem
from vector_scale_relation import VectorScaleInvariantRelation
from vector_role_frame import VectorRoleFrame
from vector_length_capacity import VectorLengthCapacity
R=Path(__file__).parent.resolve();O=R.parents[1]/'outputs';D=R/'artifacts/vector_length_capacity';assert not D.exists();D.mkdir();torch.set_num_threads(1);torch.manual_seed(71283649);random.seed(71283649);g=torch.Generator().manual_seed(81273649);cfgbytes=(R/'active_system.json').read_bytes();cfg=json.loads(cfgbytes);sys=TSISystem();core=sys.language;signals=torch.load(Path(cfg['vector_operation_signals']),weights_only=True)['vectors'];lp=R/cfg['relation_checkpoint'];lc=torch.load(lp,weights_only=True);old=torch.load(lc['old_relation_checkpoint'],weights_only=True);base=VectorScaleInvariantRelation(core,old['weights'],lc['feature_mean'],lc['feature_std']);base.geometry_head.load_state_dict(lc['weights']);role=VectorRoleFrame();role.load_state_dict(torch.load(R/cfg['role_frame_checkpoint'],weights_only=True)['weights']);role.eval();m=VectorLengthCapacity(base);opt=torch.optim.AdamW(m.residual.parameters(),lr=.001,weight_decay=0);protoL=lc['relation_target_vectors'];protected={v:hashlib.sha256((R/v).read_bytes()).hexdigest() for k,v in cfg.items() if k.endswith('_checkpoint') and isinstance(v,str) and (R/v).exists()};fixed={k:v.clone() for k,v in base.state_dict().items()}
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
# Recreate previous TRAIN generator bank, then use previously saved TRAIN actual rows.
_,_,_=actual(g,768);guardA,guardB=synth(g,384);gl,_,_,_=gold(guardA,guardB);saved=torch.load(R/'artifacts/actual_relation_repair/training_rows.pt',weights_only=True);trainA=saved['left'];trainB=saved['right']
with torch.no_grad():mask=(base.relation_vector(guardA,guardB)@protoL.T).argmax(-1)==gl;assert torch.equal(m.relation_vector(trainA,trainB),base.relation_vector(trainA,trainB))
(D/'contract.json').write_text(json.dumps(dict(steps=100,total_hidden=128,old_hidden=32,new_hidden=96,fresh_optimizer_new_parameters_only=True,train_actual_source='actual_relation_repair/training_rows.pt',train_seed=81273649,final_seed=95182764,numerical_relative_tolerance=1e-6,criterion='oldretention zero losses and fresh positive gain with no per-operation regression')));accepted=0
for step in range(1,101):
 ids=torch.randint(768,(96,),generator=g);ra,rb=synth(g,48);na,nb=synth(g,48,True);a=torch.cat([trainA[ids],ra,na]);b=torch.cat([trainB[ids],rb,nb]);y,_,_,_=gold(a,b);sw=copy.deepcopy(m.residual.state_dict());so=copy.deepcopy(opt.state_dict());opt.zero_grad();loss=torch.nn.functional.cross_entropy(10*m.relation_vector(a,b)@protoL.T,y);assert torch.isfinite(loss);loss.backward();assert all(torch.isfinite(p.grad).all() for p in m.residual.parameters());opt.step()
 with torch.no_grad():safe=bool(((m.relation_vector(guardA,guardB)@protoL.T).argmax(-1)[mask]==gl[mask]).all())
 if safe:accepted+=1
 else:m.residual.load_state_dict(sw);opt.load_state_dict(so)
 assert all(torch.equal(base.state_dict()[k],v) for k,v in fixed.items());cp=dict(model_kind='vector_length_capacity',weights=m.residual.state_dict(),optimizer=opt.state_dict(),step=step,next_index=step,torch_rng=torch.get_rng_state(),python_rng=random.getstate(),generator_rng=g.get_state(),last_batch=dict(left=a,right=b,label=y),parent_checkpoint=str(lp),parent_sha=hashlib.sha256(lp.read_bytes()).hexdigest(),native_parser_parameters=sum(p.numel() for p in m.residual.parameters()),old_hidden=32,new_hidden=96,total_hidden=128,accepted_updates=accepted,numerical_relative_tolerance=1e-6);tmp=D/f'step_{step}.tmp';torch.save(cp,tmp);os.replace(tmp,D/f'step_{step}.pt')
 if step%20==0:print(json.dumps(dict(step=step,accepted=accepted)),flush=True)
a,b,kinds=actual(torch.Generator().manual_seed(95182764),384);y,_,diff,_=gold(a,b)
with torch.no_grad():before=(base.relation_vector(a,b)@protoL.T).argmax(-1);after=(m.relation_vector(a,b)@protoL.T).argmax(-1)
hist=torch.load(R/'artifacts/vector_geometric_relation/fresh_validation.pt',weights_only=True)
with torch.no_grad():h=(m.relation_vector(hist['left'],hist['right'])@protoL.T).argmax(-1)
perop={str(i):dict(n=int((kinds==i).sum()),before=int(((before==y)&(kinds==i)).sum()),after=int(((after==y)&(kinds==i)).sum())) for i in range(6)};lost=int(((h!=hist['label'])&(hist['predicted']==hist['label'])).sum());assert all(hashlib.sha256((R/p).read_bytes()).hexdigest()==sha for p,sha in protected.items());assert (R/'active_system.json').read_bytes()==cfgbytes;report=dict(status='completed_not_deployed',n=384,before=int((before==y).sum()),after=int((after==y).sum()),historical_length_lost=lost,per_operation=perop,accepted_updates=accepted,new_parameters=cp['native_parser_parameters'],old_parameters_bitwise_unchanged=True,near_equal_n=int((diff.abs()<.01).sum()),near_equal_before=int(((before==y)&(diff.abs()<.01)).sum()),near_equal_after=int(((after==y)&(diff.abs()<.01)).sum()),eligible=lost==0 and int((after==y).sum())>int((before==y).sum()) and all(v['after']>=v['before'] for v in perop.values()),scope='One128hidden capacity trial existing length branch, independent actual-output seed; no overflowcauseproof');(O/'TSI_RELACJA_DLUGOSC_POJEMNOSC.json').write_text(json.dumps(report,indent=2));print(json.dumps(report),flush=True)
