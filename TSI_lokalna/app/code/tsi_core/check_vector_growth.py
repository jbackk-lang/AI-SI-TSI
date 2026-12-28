from pathlib import Path
import torch,json
from system import TSISystem
from vector_growth import grow_model,GrowthPolicy
R=Path(__file__).parent;torch.set_num_threads(1);cp=torch.load(R/'artifacts/best/word_vector_geometry_256_10150.pt',weights_only=True);m=TSISystem().language;p=dict(m.named_parameters());opt=torch.optim.AdamW([p[n] for n in cp['optimizer_param_names']],lr=.001,weight_decay=0);opt.load_state_dict(cp['optimizer']);before=torch.get_rng_state();new,other=grow_model(m,opt,cp['optimizer_param_names'],288);g=torch.Generator().manual_seed(591827364);x=torch.randn(128,3,96,generator=g)
with torch.no_grad():diff=float((m.operate_vectors(*x.unbind(1))-new.operate_vectors(*x.unbind(1))).abs().max())
assert diff<1e-5
for op,text in [('READ','Podaj wartość Qaza.'),('AND','Oblicz Qaza i Bepu.'),('XOR','Oblicz Qaza albo Bepu.')]:assert m.interpret(text)==new.interpret(text)
for item in other.state.values():
 for key,v in item.items():assert not isinstance(v,torch.Tensor) or torch.isfinite(v).all()
policy=GrowthPolicy();assert not policy.observe(256,1,1.2,.5)['grow'];assert not policy.observe(256,1,1.2,.5)['grow'];assert policy.observe(256,1,1.2,.5)['grow'];assert not policy.observe(384,1,1.2,.5)['grow'];report=dict(status='passed',old_width=256,new_width=288,vector_maxdiff=diff,text_preserved=True,optimizer_transplanted=True,persistent_trigger_and_cap_checked=True,scope='Controlled mechanism test, not observed spontaneous growth or newskill success');(R.parents[1]/'outputs/TSI_ROZROST_MECHANIZM_TEST.json').write_text(json.dumps(report,indent=2),encoding='utf-8');print(json.dumps(report))
