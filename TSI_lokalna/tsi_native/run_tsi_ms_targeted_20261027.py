"""One slow, bounded lesson; no automatic promotion to another subject."""
import hashlib,json,os,subprocess,sys
from pathlib import Path
import psutil

W=Path(__file__).resolve().parent
state=W/'CIAGLY_TRENING_TSI.json'
old=json.loads(state.read_text(encoding='utf-8'))
assert old['status']=='paced_lesson_finished_review_needed'
for key in ('controller_pid','training_pid'):
    pid=old.get(key)
    if pid and psutil.pid_exists(pid):
        cmd=' '.join(psutil.Process(pid).cmdline())
        assert 'train_tsi_clean_20261027.py' not in cmd and 'tsi_school_' not in cmd
stop=W/'STOP_CIAGLEGO_TRENINGU_TSI'
assert not stop.exists()
active=json.loads((W/'TSI_CLEAN_ACTIVE.json').read_text(encoding='utf-8'))
source=W/active['checkpoint']
assert hashlib.sha256(source.read_bytes()).hexdigest()==active['sha256']
run='tsi-ms-targeted-or-20261027-r1'
assert not (W/run).exists()

record=dict(status='starting_paced_single_lesson',current_run=run,current_focus='binary_or',
    controller_pid=os.getpid(),training_pid=None,previous_run=old['current_run'],
    source_checkpoint=active['checkpoint'],production_changed=False,
    paced=True,steps=32,batch_examples=6,pause_every_steps=8,pause_seconds=45,
    topic_rehearsal_every_step=False,training_separator_variants=False,
    automatic_next_topic=False,stop_marker=stop.name,ms_control=True,adaptive_learning_rate=True,separate_memory_review=True,targeted_review=True)
def report(status,**extra):
    record.update(status=status,**extra)
    state.write_text(json.dumps(record,ensure_ascii=False,indent=2),encoding='utf-8')
    print(json.dumps(record,ensure_ascii=False),flush=True)
report('starting_paced_single_lesson')
child=subprocess.Popen([sys.executable,'-X','utf8','-B',str(W/'train_tsi_clean_20261027.py'),
    '--run',run,'--resume',str(source),'--identity-first','--identity-contrastive',
    '--timdr','--binary-stage','or','--paced','--ms-control','--learning-rate','0.00005'],cwd=W)
report('training_ms_controlled_single_lesson',training_pid=child.pid)
code=child.wait()
report('stopped_by_user' if stop.exists() else 'paced_lesson_finished_review_needed' if code==0 else 'failed',exit_code=code)
