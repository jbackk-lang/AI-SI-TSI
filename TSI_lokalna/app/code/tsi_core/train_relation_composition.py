from pathlib import Path
import torch,random,json,hashlib,os,shutil
from system import TSISystem
from vector_scale_relation import VectorScaleInvariantRelation
from vector_relation_composition import VectorRelationComposition
R=Path(__file__).parent.resolve();O=R.parents[1]/'outputs';D=R/'artifacts/vector_relation_composition';assert not D.exists();assert shutil.disk_usage(R).free>1024**3;D.mkdir();torch.set_num_threads(1);torch.manual_seed(61482739);random.seed(61482739);g=torch.Generator().manual_seed(87129364)
system=TSISystem();configpath=R/'active_system.json';configbytes=configpath.read_bytes();cfg=json.loads(configbytes);pairpath=R/cfg['relation_checkpoint'];cp=torch.load(pairpath,weights_only=True);old=torch.load(cp['old_relation_checkpoint'],weights_only=True);pair=VectorScaleInvariantRelation(system.language,old['weights'],cp['feature_mean'],cp['feature_std']);pair.geometry_head.load_state_dict(cp['weights']);pair.eval()
for p in pair.parameters():p.requires_grad_(False)
fixed={k:v.clone() for k,v in pair.state_dict().items()};proto=cp['relation_target_vectors'];m=VectorRelationComposition();opt=torch.optim.AdamW(m.parameters(),lr=.003,weight_decay=0)
# Generator-only qualitative contract, absent from model/API.
patterns=[[(0,0),(0,1),(1,0)],[(1,1)],[(2,2),(2,1),(1,2)],[(0,2),(2,0)]]
def batch(gen,n=192):
 labels=torch.arange(n)%4;edge=torch.tensor([patterns[int(y)][int(torch.randint(len(patterns[int(y)]),(1,),generator=gen))] for y in labels]);lengths=torch.ones(n,3)
 for j in range(2):
  ratio=.25+.5*torch.rand(n,generator=gen);lengths[:,j+1]=lengths[:,j]*torch.where(edge[:,j]==0,1/ratio,torch.where(edge[:,j]==2,ratio,torch.ones(n)))
 # Only endpoint zeros respecting generated qualitative labels, and allzero equal chain.
 z=torch.rand(n,generator=gen)<.15;lengths[(edge[:,0]==0)&z,0]=0;lengths[(edge[:,1]==2)&z,2]=0;lengths[(labels==1)&z]=0
 scales=torch.exp(torch.log(torch.tensor(.001))+(torch.log(torch.tensor(4.))-torch.log(torch.tensor(.001)))*torch.rand(n,1,generator=gen));lengths*=scales
 entities=torch.randn(n,3,96,generator=gen);entities=entities/entities.norm(dim=-1,keepdim=True)*lengths[:,:,None]
 with torch.no_grad():
  p=(10*pair.relation_vector(entities[:,0],entities[:,1])@proto.T).softmax(-1);q=(10*pair.relation_vector(entities[:,1],entities[:,2])@proto.T).softmax(-1)
 return dict(ab=p@proto,bc=q@proto,label=labels,entities=entities,edge_labels=edge)
for step in range(1,101):
 row=batch(g);opt.zero_grad();v,logits=m(row['ab'],row['bc']);loss=torch.nn.functional.cross_entropy(logits,row['label']);loss.backward();assert torch.isfinite(loss);assert all(p.grad is None or torch.isfinite(p.grad).all() for p in m.parameters());opt.step();assert all(torch.isfinite(p).all() for p in m.parameters());assert all(torch.equal(pair.state_dict()[k],v) for k,v in fixed.items());state=dict(model_kind='vector_relation_composition',weights=m.state_dict(),optimizer=opt.state_dict(),step=step,next_index=step,torch_rng=torch.get_rng_state(),python_rng=random.getstate(),generator_rng=g.get_state(),last_batch=row,pair_checkpoint=str(pairpath),pair_sha=hashlib.sha256(pairpath.read_bytes()).hexdigest(),source_sha=cfg['language_sha'],native_parser_parameters=sum(p.numel() for p in m.parameters()),scope='Qualitative two-edge length composition; fourth category underdetermined is separate from core ternary logic');tmp=D/f'step_{step}.tmp';torch.save(state,tmp);os.replace(tmp,D/f'step_{step}.pt')
 if step%20==0:print(json.dumps(dict(step=step,loss=float(loss.detach()),correct=int((logits.argmax(-1)==row['label']).sum()),n=192)),flush=True)
held=batch(torch.Generator().manual_seed(39182765),800)
with torch.no_grad():v,logits=m(held['ab'],held['bc']);guess=logits.argmax(-1)
torch.save(dict(**held,predicted=guess),D/'fresh_validation.pt');assert all(torch.equal(pair.state_dict()[k],v) for k,v in fixed.items());assert configpath.read_bytes()==configbytes
report=dict(status='completed_not_deployed',fresh_n=800,fresh_correct=int((guess==held['label']).sum()),perclass={name:dict(n=200,correct=int(((guess==held['label'])&(held['label']==i)).sum())) for i,name in enumerate(['shorter','equal','longer','composition_indeterminate'])},pair_core_bitwise_unchanged=True,active_config_unchanged=True,new_parameters=state['native_parser_parameters'],scope=state['scope'],note='Single held vector seed; qualitative generator labels only. No general language claim.')
(O/'TSI_RELACJE_KOMPOZYCJA_NAUKA.json').write_text(json.dumps(report,indent=2));print(json.dumps(report),flush=True)
