"""Twenty further Lightning updates, then actual-response and state checks."""
import json,os,runpy,sys
from pathlib import Path
root=Path(__file__).parent
out=(root/'lightning-training-20261101.stdout.log').open('a',encoding='utf-8',buffering=1)
err=(root/'lightning-training-20261101.stderr.log').open('a',encoding='utf-8',buffering=1)
sys.stdout=out;sys.stderr=err;os.dup2(out.fileno(),1);os.dup2(err.fileno(),2)
trial=root/'tsi_rebuild_20261028/runs/context-lightning-8m-20261101-1'
state=json.loads((trial/'status.json').read_text(encoding='utf-8'))
if state.get('state')!='finished':raise RuntimeError('Inspect the previous process before continuing')
import torch
torch.set_num_threads(2)
checkpoint=torch.load(trial/'checkpoints/final.ckpt',map_location='cpu',weights_only=False)
target=checkpoint['global_step']+20
del checkpoint
sys.argv=[str(root/'train_lightning_tsi_20261101.py'),'--steps',str(target),'--resume']
runpy.run_path(sys.argv[0],run_name='__main__')
runpy.run_path(str(root/'verify_lightning_checkpoint_20261101.py'),run_name='__main__')
