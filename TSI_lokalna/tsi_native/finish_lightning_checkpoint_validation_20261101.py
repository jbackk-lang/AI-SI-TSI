"""Repair RNG-only native export, then verify two exact resumed updates."""
import json,os,runpy,sys
from pathlib import Path
root=Path(__file__).parent
out=(root/'lightning-training-20261101.stdout.log').open('a',encoding='utf-8',buffering=1)
err=(root/'lightning-training-20261101.stderr.log').open('a',encoding='utf-8',buffering=1)
sys.stdout=out;sys.stderr=err;os.dup2(out.fileno(),1);os.dup2(err.fileno(),2)
import torch
from tsi_rebuild_20261028.snapshots import SnapshotQueue,_json
from tsi_rebuild_20261028.learning_head import advance,head_run
torch.set_num_threads(2)
run='context-lightning-8m-20261101-1';trial=root/'tsi_rebuild_20261028/runs'/run
if head_run()!=run:raise RuntimeError('Learning lineage changed; inspect before continuing')
origin=json.loads((trial/'origin.json').read_text(encoding='utf-8'))
checkpoint=torch.load(trial/'checkpoints/final.ckpt',map_location='cpu',weights_only=False)
queue=SnapshotQueue(trial/'snapshots');native=queue.load()
assert checkpoint['global_step']==8 and native['step']==checkpoint['tsi_parent_step']+8
assert all(torch.equal(v,checkpoint['state_dict']['model.'+k]) for k,v in {**native['weights'],**native['context_reader_weights']}.items())
if not torch.equal(native['torch_rng'],checkpoint['tsi_rng']['torch']):
 corrected={**native,'python_rng':checkpoint['tsi_rng']['python'],'torch_rng':checkpoint['tsi_rng']['torch'],
   'cuda_rng':checkpoint['tsi_rng']['cuda'],'rng_export_corrected':True}
 queue.save(corrected,native['step']);advance(run,origin['parent_run'])
 _json(trial/'rng-export-correction.json',dict(weights_changed=False,optimizer_changed=False,
    step=native['step'],source='owned standard Lightning checkpoint',cause='reference-module initialization during evaluation consumed RNG'))
del native,checkpoint
sys.argv=[str(root/'train_lightning_tsi_20261101.py'),'--steps','10','--resume']
runpy.run_path(sys.argv[0],run_name='__main__')
runpy.run_path(str(root/'verify_lightning_checkpoint_20261101.py'),run_name='__main__')
