"""One conditional-answer correction from the latest complete checkpoint."""
import os,sys,runpy
from pathlib import Path
root=Path(__file__).parent
out=(root/'dialogue-training-20261101.stdout.log').open('a',encoding='utf-8',buffering=1)
err=(root/'dialogue-training-20261101.stderr.log').open('a',encoding='utf-8',buffering=1)
sys.stdout=out;sys.stderr=err;os.dup2(out.fileno(),1);os.dup2(err.fileno(),2)
sys.argv=[str(root/'train_dialogue_lightning_20261101.py'),'--conditioning',*(['--shared-input'] if '--shared-input' in sys.argv else []),*(['--full-epoch'] if '--full-epoch' in sys.argv else []),*(['--resume'] if '--resume' in sys.argv else [])]
runpy.run_path(sys.argv[0],run_name='__main__')
import json,torch
from tsi_rebuild_20261028.snapshots import SnapshotQueue,_json
from tsi_rebuild_20261028.learning_head import head_run
from context_span_reader_20261101 import load_student
from dialogue_generator_20261101 import loss
torch.set_num_threads(2)
trial=root/'tsi_rebuild_20261028/runs'/head_run()
model=load_student(SnapshotQueue(trial/'snapshots').load());model.eval()
data=json.loads((root/'dialogue_data/polish-dialogue-curriculum.json').read_text(encoding='utf-8'))
rows=data['validation'][:8]
wrong=[{**r,'source':rows[(i+1)%len(rows)]['source']} for i,r in enumerate(rows)]
with torch.no_grad():correct=float(loss(model,rows));shuffled=float(loss(model,wrong))
report=dict(correct_source_loss=correct,shuffled_source_loss=shuffled,wrong_minus_correct=shuffled-correct,
 examples=len(rows),weights_modified=False,scope='same held-out source-conditioning diagnostic')
_json(trial/'question-conditioning-diagnosis.json',report)
print(json.dumps(dict(event='conditioning_diagnostic',**report)),flush=True)
