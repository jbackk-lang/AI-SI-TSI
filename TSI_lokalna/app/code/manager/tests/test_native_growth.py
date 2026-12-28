from pathlib import Path
import sys,json,pytest,torch
R=Path(__file__).resolve().parents[2]/'tsi_core';sys.path.insert(0,str(R))
from system import TSISystem
from vector_growth import GrowthPolicy,grow_model
@pytest.fixture(scope='module')
def core():torch.set_num_threads(1);return TSISystem()
def test_actual_native_core_is_larger(core):
 assert core.language.expansion_width==512
 assert core.active_configuration['combined_parameters_shared_base_once']==2168274
 assert sum(p.numel() for n,p in core.language.named_parameters() if not n.startswith('memory.'))==2054186
@pytest.mark.parametrize('text',['Podaj wartość Qaza.','Podaj negację Bepu.','Oblicz Qaza i Bepu.','Oblicz Qaza albo Bepu.'])
def test_native_text_survived(core,text):
 before=json.loads((R/'artifacts/native_growth_512/active_system_before.json').read_text());old=TSISystem(R/before['language_checkpoint'],R/before['logic_checkpoint'])
 assert old.reply([['Qaza',0],['Bepu',1]],text)==core.reply([['Qaza',0],['Bepu',1]],text)
def test_native_relations_and_composition_work(core):
 a=[0.1]*96;b=[0.2]*96;c=[0.3]*96
 assert core.relation_reply(a,b)['relation']
 assert core.compose_relation_reply(a,b,c)['relation']
 assert core.direction_relation_reply(a,b)['relation']
def test_forgetting_triggers_capacity_growth():
 policy=GrowthPolicy()
 assert policy.observe(512,1,1.6,0)['grow']
 assert policy.observe(1024,1,2,0)['grow'] is False
 policy=GrowthPolicy()
 assert not policy.observe(512,1,1.1,0)['grow']
 assert not policy.observe(512,1,1.1,0)['grow']
 assert policy.observe(512,1,1.1,0)['grow']
def test_next_growth_preserves_vectors_and_optimizer(core):
 cfg=core.active_configuration;cp=torch.load(R/cfg['language_checkpoint'],weights_only=True,map_location='cpu');names=cp['optimizer_param_names'];params=dict(core.language.named_parameters());opt=torch.optim.AdamW([params[n] for n in names],lr=.001,weight_decay=0);opt.load_state_dict(cp['optimizer']);grown,newopt=grow_model(core.language,opt,names,640)
 x=torch.randn(32,3,96,generator=torch.Generator().manual_seed(19218))
 with torch.no_grad():a=core.language.operate_vectors(*x.unbind(1));b=grown.operate_vectors(*x.unbind(1))
 assert torch.allclose(a,b,atol=1e-5,rtol=0)
 assert all(not isinstance(v,torch.Tensor) or torch.isfinite(v).all() for row in newopt.state.values() for v in row.values())
