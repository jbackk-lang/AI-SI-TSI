"""Continue the same model after its current bounded stage; honour user STOP."""
import json,subprocess,sys,time
from pathlib import Path
W=Path(__file__).resolve().parent
current=W/'evidence-logic-20261026-v3'
state=W/'NEXT_LOGIC_TRAINING_20261026.json'
def write(status,**extra):state.write_text(json.dumps(dict(status=status,waiting_for=current.name,next_run='evidence-modes-20261026-v4',production_changed=False,**extra),ensure_ascii=False,indent=2),encoding='utf-8')
write('waiting_for_current_training_to_finish',reset_weights=False,restore_optimizer=True)
start=time.monotonic()
while not (current/'result.json').exists():
    if (current/'STOP').exists():write('cancelled_by_stop');raise SystemExit(0)
    if time.monotonic()-start>5400:write('needs_attention_timeout');raise SystemExit(1)
    time.sleep(10)
if (current/'STOP').exists():write('cancelled_by_stop');raise SystemExit(0)
progress=json.loads((current/'progress.json').read_text(encoding='utf-8'))
if progress.get('prior_roles_retained',0)<116 or progress.get('language_retained',0)<32:
    write('cancelled_due_to_drastic_regression');raise SystemExit(1)
resume=current/'latest-training.pt';reference=current/'candidate.pt'
if not resume.exists() or not reference.exists():write('needs_attention_missing_checkpoint');raise SystemExit(1)
command=[sys.executable,'-X','utf8','-B',str(W/'train_evidence_generator_20261026.py'),
 '--run','evidence-modes-20261026-v4','--resume',str(resume),'--accepted-reference',str(reference),
 '--logic-lessons','--seconds','1800','--steps','2000','--calibration-steps','0','--reader-lr','0.000001']
write('starting_continuation',reset_weights=False,restore_optimizer=True)
# Child remains in this tool's console, without opening a Windows window.
training=subprocess.Popen(command,cwd=W)
protocol=W/'evidence-modes-20261026-v4/protocol.json'
while not protocol.exists() and training.poll() is None:time.sleep(1)
watch=None
if protocol.exists():
    watch=subprocess.Popen([sys.executable,'-X','utf8','-B',str(W/'watch_evidence_training_20261026.py'),'--run','evidence-modes-20261026-v4','--session','0'],cwd=W)
write('training',training_pid=training.pid,reset_weights=False,restore_optimizer=True)
code=training.wait()
write('completed' if code==0 else 'failed',exit_code=code)
if watch is not None:
    try:watch.wait(timeout=15)
    except subprocess.TimeoutExpired:watch.terminate()
raise SystemExit(code)
