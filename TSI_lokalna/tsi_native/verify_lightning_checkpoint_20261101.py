"""Verify owned Lightning/native checkpoints describe the same continuing state."""
import json
from pathlib import Path
import torch
import random
from context_span_reader_20261101 import load_student
from context_training_objective_20261101 import training_loss
from field_relation_curriculum_20261101 import relation_pairs
from tsi_rebuild_20261028.train import dataset
from tsi_rebuild_20261028.optimizer_state import restore_optimizer
from tsi_rebuild_20261028.snapshots import SnapshotQueue,_json
ROOT=Path(__file__).parent
root=ROOT/'tsi_rebuild_20261028/runs/context-lightning-8m-20261101-1'
native=SnapshotQueue(root/'snapshots').load()
# This is an owned checkpoint written by this local training run.
checkpoint=torch.load(root/'checkpoints/final.ckpt',map_location='cpu',weights_only=False)
weights={**native['weights'],**native['context_reader_weights']}
assert all(torch.equal(value,checkpoint['state_dict']['model.'+name]) for name,value in weights.items())
assert native['step']==checkpoint['tsi_parent_step']+checkpoint['global_step']
assert native['python_rng']==checkpoint['tsi_rng']['python']
assert torch.equal(native['torch_rng'],checkpoint['tsi_rng']['torch'])
saved=checkpoint['optimizer_states'][0];exported=native['optimizer']
assert saved['param_groups']==exported['param_groups']
assert saved['state'].keys()==exported['state'].keys()
for key,state in saved['state'].items():
 for name,value in state.items():
  other=exported['state'][key][name]
  assert torch.equal(value,other) if torch.is_tensor(value) else value==other
report=dict(passed=True,weights_equal=True,optimizer_equal=True,python_rng_equal=True,
 torch_rng_equal=True,global_step=checkpoint['global_step'],absolute_step=native['step'])
archives=list(root.glob('checkpoint-before-resume-step-*.ckpt'))
previous=native
if archives:
 old=torch.load(max(archives,key=lambda p:int(p.stem.rsplit('-',1)[1])),map_location='cpu',weights_only=False)
 old_weights={name.removeprefix('model.'):v for name,v in old['state_dict'].items()}
 previous={**native,'step':old['tsi_parent_step']+old['global_step'],
  'weights':{k:v for k,v in old_weights.items() if not k.startswith('context_reader.')},
  'context_reader_weights':{k:v for k,v in old_weights.items() if k.startswith('context_reader.')},
  'optimizer':old['optimizer_states'][0],'python_rng':old['tsi_rng']['python'],
  'torch_rng':old['tsi_rng']['torch'],'cuda_rng':old['tsi_rng']['cuda']}
if 0<native['step']-previous['step']<=2:
 # Compare resumed updates with the exact uninterrupted mathematical updates.
 torch.set_num_threads(2);manual=load_student(previous);opt=restore_optimizer(manual,previous['optimizer'])
 rng=random.Random();rng.setstate(previous['python_rng']);torch.set_rng_state(previous['torch_rng'])
 manual.train();data=dataset()
 for _ in range(native['step']-previous['step']):
  opt.zero_grad(set_to_none=True);loss=training_loss(manual,relation_pairs(rng,12),rng,data)
  loss.backward();torch.nn.utils.clip_grad_norm_(manual.parameters(),1.,error_if_nonfinite=True);opt.step()
 difference=max(float((value-weights[name]).abs().max()) for name,value in manual.state_dict().items())
 assert difference<=1e-6
 assert rng.getstate()==native['python_rng'] and torch.equal(torch.get_rng_state(),native['torch_rng'])
 report.update(resumed_updates=native['step']-previous['step'],resume_parameter_difference=difference,
   resume_matches_uninterrupted_updates=True)
if (root/'checkpoint-integrity.json').exists():
 _json(root/f'checkpoint-integrity-before-{native["step"]}.json',json.loads((root/'checkpoint-integrity.json').read_text(encoding='utf-8')))
_json(root/'checkpoint-integrity.json',report)
print(json.dumps(report),flush=True)
