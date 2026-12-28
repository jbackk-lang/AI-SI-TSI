from pathlib import Path
import torch,json,copy,hashlib,shutil,ast
from system import TSISystem
from word_vector_geometry_core import WordVectorGeometryCore
R=Path(__file__).parent;torch.set_num_threads(1);oldsys=TSISystem();cfg=json.loads((R/'active_system.json').read_text(encoding='utf-8'));parent=R/cfg['language_checkpoint'];cp=torch.load(parent,weights_only=True);new=WordVectorGeometryCore(oldsys.language.memory,256)
source=(R/'compare_vector_capacity.py').read_text(encoding='utf-8-sig');tree=ast.parse(source);fn=next(n for n in tree.body if isinstance(n,ast.FunctionDef) and n.name=='transfer');ns={};exec(compile(ast.Module(body=[fn],type_ignores=[]),'<transfer>','exec'),ns);transfer=ns['transfer'];state=new.trainable_state()
with torch.no_grad():
 for k,v in cp['weights'].items():transfer(state[k],k,v)
new.load_trainable_state(state);params=dict(new.named_parameters());opt=copy.deepcopy(cp['optimizer'])
for id_,name in zip(opt['param_groups'][0]['params'],cp['optimizer_param_names']):
 for key,v in list(opt['state'][id_].items()):
  if isinstance(v,torch.Tensor) and v.ndim>0 and v.shape!=params[name].shape:
   enlarged=torch.zeros_like(params[name]);transfer(enlarged,name,v);opt['state'][id_][key]=enlarged
assert all(torch.isfinite(v).all() for v in state.values());assert all(torch.count_nonzero(v)==0 for k,v in state.items() if k.startswith(('expansion_operator.','expansion_arguments.')))
g=torch.Generator().manual_seed(572918364);vectors=torch.randn(1200,3,96,generator=g);vectors=vectors/vectors.norm(dim=-1,keepdim=True)*(.3+1.7*torch.rand(1200,3,1,generator=g))
with torch.no_grad():a=oldsys.language.operate_vectors(*vectors.unbind(1));b=new.operate_vectors(*vectors.unbind(1))
diff=float((a-b).abs().max());assert diff<1e-5
path=R/'artifacts/best/word_vector_geometry_256_lossless_transfer.pt';assert not path.exists();native=sum(p.numel() for name,p in params.items() if not name.startswith('memory.'));torch.save(dict(cp,weights=state,optimizer=opt,expansion_width=256,native_parser_parameters=native,transfer_parent_sha=cfg['language_sha'],scope='Function-preserving capacity expansion of active2500 to256; no new trainedgain; optimizer moments mapped/newzero'),path)
candidate=TSISystem(path);rows=json.loads((R.parents[1]/'outputs/TSI_ANGIELSKIE_WEJSCIE_AKTYWNE_TEST.json').read_text(encoding='utf-8'))['rows']
for row in rows:
 for lang,key in [('pl','polish'),('en','english')]:
  a=oldsys.reply(row['facts'],row[key],language=lang);b=candidate.reply(row['facts'],row[key],language=lang);assert a['parsed']==b['parsed'] and a['answer']==b['answer']
backup=R/'artifacts/vector256_activation_backup';backup.mkdir();shutil.copy2(R/'active_system.json',backup/'active_system.json');shutil.copy2(R/'system.py',backup/'system.py');cfg.update(language_checkpoint=str(path.relative_to(R)),language_sha=hashlib.sha256(path.read_bytes()).hexdigest(),native_parser_parameters=native,combined_parameters_shared_base_once=native+108725+5363,reason='User largercore deployment via function-preserving active2500->256 transfer; trained9150 remains separate candidate',capacity_transfer_vector_max_difference=diff)
(R/'active_system.json').write_text(json.dumps(cfg,indent=2),encoding='utf-8');active=TSISystem();assert active.language.expansion_width==256
report=dict(status='activated_local256',native_parser_parameters=native,combined_parameters_shared_base_once=native+108725+5363,vector_cases=1200,vector_max_abs_difference=diff,text_cases=252,text_losses=0,checkpoint_sha=cfg['language_sha'],scope='Capacity growth preserves old activefunction; trained9150notactivated/not newlearninggain; no app8791change')
(R.parents[1]/'outputs/TSI_RDZEN_256_WDROZENIE.json').write_text(json.dumps(report,indent=2),encoding='utf-8');print(json.dumps(report))
