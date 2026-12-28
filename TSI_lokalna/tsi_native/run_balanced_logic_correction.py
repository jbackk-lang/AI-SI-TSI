"""One bounded corrective round, preserving old weights and user stop control."""
import json,os,subprocess,sys,time
from pathlib import Path
import psutil

W=Path(__file__).resolve().parent
stop=W/'STOP_CIAGLEGO_TRENINGU_TSI'
reason='Correct class collapse: F/U recall zero and scalar/set format mixing.'
assert stop.read_text(encoding='utf-8').strip()==reason, 'A different stop request must be respected'
prior=W/'integrated-continuous-1793047647-5'
assert (prior/'latest-training.pt').exists() and (prior/'candidate.pt').exists()
state=W/'CIAGLY_TRENING_TSI.json'
old=json.loads(state.read_text(encoding='utf-8'))
# The obsolete round is stopped and only evaluating its unchanged reference.
# Its preceding working snapshot is preserved; do not touch unrelated Python jobs.
if old.get('current_run')=='integrated-continuous-1793050265-6' and old.get('training_pid'):
    assert (W/old['current_run']/'STOP').exists()
    try:
        process=psutil.Process(old['training_pid'])
        command=' '.join(process.cmdline())
        assert 'train_evidence_generator_20261026.py' in command and old['current_run'] in command
        for child in process.children(recursive=True):child.terminate()
        process.terminate()
    except psutil.NoSuchProcess:pass
    deadline=time.monotonic()+45
    while psutil.pid_exists(old['controller_pid']) and time.monotonic()<deadline:time.sleep(1)
    assert not psutil.pid_exists(old['controller_pid']), 'Previous controller has not exited'
assert stop.read_text(encoding='utf-8').strip()==reason
stop.unlink()
run='integrated-balanced-logic-20261026-v1'
record=dict(status='starting_balanced_correction',current_run=run,previous_run=prior.name,
            controller_pid=os.getpid(),round_number=1,continuous_until_stop=False,
            balanced_classes=True,stop_marker=stop.name,production_changed=False)
def report(status,**extra):
    record.update(status=status,**extra)
    state.write_text(json.dumps(record,ensure_ascii=False,indent=2),encoding='utf-8')
    print(json.dumps(record,ensure_ascii=False),flush=True)
report('starting_balanced_correction')
command=[sys.executable,'-X','utf8','-B',str(W/'train_evidence_generator_20261026.py'),
         '--run',run,'--integrated','--resume',str(prior/'latest-training.pt'),
         '--accepted-reference',str(prior/'candidate.pt'),'--baseline-cache',str(prior),
         '--logic-lessons','--balanced-logic','--seconds','1800','--steps','80',
         '--calibration-steps','0','--reader-lr','0.000001','--encoder-lr','0.0000001',
         '--pause-every','10','--pause-seconds','3','--consolidation-every','10','--consolidation-updates','2']
child=subprocess.Popen(command,cwd=W)
report('training_balanced_correction',training_pid=child.pid)
while child.poll() is None:
    if stop.exists() and (W/run).exists():(W/run/'STOP').write_text('User stop requested.',encoding='utf-8')
    time.sleep(2)
report('corrective_round_completed' if child.returncode==0 else 'failed',exit_code=child.returncode)
