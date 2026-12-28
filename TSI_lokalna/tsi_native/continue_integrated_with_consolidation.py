"""One bounded continuation with short rests and lower-rate rehearsal."""
import json,subprocess,sys,time
from pathlib import Path
W=Path(__file__).resolve().parent;R=W/'integrated-joint-20261026-v3'
state=W/'NEXT_INTEGRATED_TRAINING_20261026.json'
def record(status,**extra):state.write_text(json.dumps(dict(status=status,current=R.name,next_run='integrated-joint-20261026-v4',one_integrated_model=True,pause_every_updates=10,pause_seconds=3,consolidation_every_updates=10,consolidation_updates=2,consolidation_learning_rate_factor=0.25,reset_weights=False,restore_optimizer=True,production_changed=False,**extra),ensure_ascii=False,indent=2),encoding='utf-8')
record('waiting_for_current_round')
start=time.monotonic()
while not (R/'result.json').exists():
    if (R/'STOP').exists():record('cancelled_by_stop');raise SystemExit(0)
    if time.monotonic()-start>5400:record('needs_attention_timeout');raise SystemExit(1)
    time.sleep(10)
progress=json.loads((R/'progress.json').read_text(encoding='utf-8'))
if (R/'STOP').exists() or progress['prior_roles_retained']<116 or progress['language_retained']<32:
    record('cancelled_after_stop_or_severe_regression');raise SystemExit(0)
import torch
torch.set_num_threads(1)
reference=R/'candidate.pt';working=R/'latest-training.pt'
old_protocol=json.loads((R/'logic-protocol.json').read_text(encoding='utf-8'))
old_reference=Path(old_protocol['accepted_reference'])
if not old_reference.is_absolute():old_reference=W/old_reference
candidate=torch.load(reference,map_location='cpu',weights_only=True)
old=torch.load(old_reference,map_location='cpu',weights_only=True)
same=candidate['weights'].keys()==old['weights'].keys() and all(torch.equal(v,old['weights'][n]) for n,v in candidate['weights'].items())
del candidate,old
command=[sys.executable,'-X','utf8','-B',str(W/'train_evidence_generator_20261026.py'),'--run','integrated-joint-20261026-v4','--integrated','--resume',str(working),'--accepted-reference',str(reference),'--logic-lessons','--seconds','1800','--steps','2000','--calibration-steps','0','--reader-lr','0.000001','--encoder-lr','0.0000001','--pause-every','10','--pause-seconds','3','--consolidation-every','10','--consolidation-updates','2']
if same:command+=['--baseline-cache',str(R)]
record('starting',reuse_unchanged_reference=same)
training=subprocess.Popen(command,cwd=W)
next_run=W/'integrated-joint-20261026-v4'
while not (next_run/'protocol.json').exists() and training.poll() is None:time.sleep(1)
watch=None
if (next_run/'protocol.json').exists():watch=subprocess.Popen([sys.executable,'-X','utf8','-B',str(W/'watch_evidence_training_20261026.py'),'--run',next_run.name,'--session','0'],cwd=W)
record('training',training_pid=training.pid,reuse_unchanged_reference=same)
code=training.wait();record('completed' if code==0 else 'failed',exit_code=code)
if watch:
    try:watch.wait(timeout=15)
    except subprocess.TimeoutExpired:watch.terminate()
raise SystemExit(code)
