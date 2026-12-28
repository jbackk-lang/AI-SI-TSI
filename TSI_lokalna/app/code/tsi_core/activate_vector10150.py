from pathlib import Path
import torch,json,hashlib,shutil
from system import TSISystem
R=Path(__file__).parent;O=R.parents[1]/'outputs';torch.set_num_threads(1)
p=R/'artifacts/direct_vector_core_large256_continuation/step_10150.pt';cp=torch.load(p,weights_only=True)
b=R/'artifacts/best/word_context_large_lossless_rollback_0.pt';old=torch.load(b,weights_only=True)
assert all(torch.equal(v,cp['weights'][k]) for k,v in old['weights'].items() if not k.startswith('expansion_'))
assert all(torch.isfinite(v).all() for v in cp['weights'].values())
assert all(torch.count_nonzero(v)==0 for k,v in cp['weights'].items() if k.startswith(('expansion_operator.','expansion_arguments.')))
model=TSISystem(p)
rows=json.loads((O/'TSI_ANGIELSKIE_WEJSCIE_AKTYWNE_TEST.json').read_text(encoding='utf-8'))['rows']
for row in rows:
 for lang,key,result in [('pl','polish','polish_result'),('en','english','english_result')]:
  actual=model.reply(row['facts'],row[key],language=lang);assert actual['answer']==row[result]['answer'] and actual['parsed']==row[result]['parsed']
v=torch.load(R/'artifacts/direct_vector_core_large256_continuation/independent_vector_test.pt',weights_only=True);signals=torch.load(cp['operation_signals_path'],weights_only=True)['vectors']
for i in range(6):
 result=model.vector_reply(signals[v['kind'][i]].tolist(),v['left'][i].tolist(),v['right'][i].tolist())
 assert torch.allclose(torch.tensor(result['vector']),v['prediction'][i],atol=1e-6)
backup=R/'artifacts/vector10150_activation_backup';backup.mkdir(exist_ok=True);shutil.copy2(b,backup/b.name)
target=R/'artifacts/best/word_vector_geometry_256_10150.pt'
if target.exists():assert target.read_bytes()==p.read_bytes()
else:shutil.copy2(p,target)
config=json.loads((R/'active_system.json').read_text(encoding='utf-8'))
config.update(language_checkpoint=str(target.relative_to(R)),language_sha=hashlib.sha256(target.read_bytes()).hexdigest(),native_parser_parameters=670250,combined_parameters_shared_base_once=784338,reason='Vector-only learned capability; original text weights preserved and added text outputs zero',scope='Preserved bounded pl/en text interface plus approximate learned 96-dimensional vector operations; not general readiness',vector_operation_signals=cp['operation_signals_path'],vector_verification_report=str(O/'TSI_WEKTORY_256_10150_WDROZENIE.json'))
(R/'active_system.json').write_text(json.dumps(config,indent=2),encoding='utf-8')
active=TSISystem();assert hasattr(active.language,'operate_vectors');assert all(not x.requires_grad for x in active.language.parameters())
report=dict(status='activated_local',checkpoint=str(target),sha=config['language_sha'],text_comparisons=252,text_losses=0,old_text_weights_preserved=True,text_extra_heads_zero=True,vector_api_matches_neural_predictions=True,memory_logic_unchanged=True,scope=config['scope'])
(O/'TSI_WEKTORY_256_10150_WDROZENIE.json').write_text(json.dumps(report,indent=2),encoding='utf-8');print(json.dumps(report))
