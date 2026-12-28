"""User-requested full rollback, then joint training against fixed rules."""
import hashlib,json,os,subprocess,sys,time
from pathlib import Path
import psutil

W=Path(__file__).resolve().parent
state=W/'CIAGLY_TRENING_TSI.json';stop=W/'STOP_CIAGLEGO_TRENINGU_TSI'
reason='Rollback requested by user: restart from integrated-joint-20261026-v3 with balanced logic.'
assert stop.read_text(encoding='utf-8-sig').strip()==reason
archive=W/'integrated-balanced-logic-20261026-v1/latest-training.pt'
assert archive.exists(),'The current working weights must be saved first'
old=json.loads(state.read_text(encoding='utf-8'))
assert old['current_run'] in ('integrated-balanced-logic-20261026-v1','integrated-rollback-rules-20261026-v1')
if old['current_run']=='integrated-rollback-rules-20261026-v1':
    deadline=time.monotonic()+90
    while not (W/old['current_run']/'latest-training.pt').exists() and time.monotonic()<deadline:time.sleep(1)
    assert (W/old['current_run']/'latest-training.pt').exists(),'Preserve the interrupted working state first'
try:
    job=psutil.Process(old['training_pid'])
    command=' '.join(job.cmdline())
    assert 'train_evidence_generator_20261026.py' in command and old['current_run'] in command
    # The STOP checkpoint already exists. Only obsolete final evaluation is
    # interrupted; the saved checkpoint and its optimizer remain available.
    for child in job.children(recursive=True):child.terminate()
    job.terminate()
except psutil.NoSuchProcess:pass
deadline=time.monotonic()+45
while psutil.pid_exists(old['controller_pid']) and time.monotonic()<deadline:time.sleep(1)
assert not psutil.pid_exists(old['controller_pid']),'Old controller has not exited'
assert stop.read_text(encoding='utf-8-sig').strip()==reason
stop.unlink()
prior=W/'integrated-joint-20261026-v3'
run='integrated-rollback-rules-20261026-v2'
assert (prior/'latest-training.pt').exists() and not (W/run).exists()
record=dict(status='starting_rollback',current_run=run,previous_run=prior.name,
            controller_pid=os.getpid(),round_number=1,production_changed=False,
            continuous_until_stop=False,balanced_classes=True,stop_marker=stop.name,
            restored_working_step=572,whole_model_and_optimizer_restored=True,
            fixed_logic_and_set_rules=True,larger_sets_enabled=False,
            preserved_current_checkpoint=str(archive.relative_to(W)),
            older_rollback_points=[str(p.relative_to(W)) for p in [W/'integrated-joint-20261026-v2/latest-training.pt',W/'integrated-joint-20261026-v1/latest-training.pt'] if p.exists()])
def report(status,**extra):
    record.update(status=status,**extra)
    state.write_text(json.dumps(record,ensure_ascii=False,indent=2),encoding='utf-8')
    (W/'COFNIECIE_WAG_I_REGULY_20261026.json').write_text(json.dumps(record,ensure_ascii=False,indent=2),encoding='utf-8')
    print(json.dumps(record,ensure_ascii=False),flush=True)
report('starting_rollback')
command=[sys.executable,'-X','utf8','-B',str(W/'train_evidence_generator_20261026.py'),
         '--run',run,'--integrated','--resume',str(prior/'latest-training.pt'),
         '--accepted-reference',str(prior/'candidate.pt'),'--baseline-cache',str(prior),
         '--logic-lessons','--balanced-logic','--set-relations',
         '--seconds','1800','--steps','80','--calibration-steps','0',
         '--reader-lr','0.000001','--encoder-lr','0.0000001',
         '--pause-every','10','--pause-seconds','3','--consolidation-every','10','--consolidation-updates','2']
child=subprocess.Popen(command,cwd=W)
report('training_after_rollback',training_pid=child.pid)
while child.poll() is None:
    if stop.exists() and (W/run).exists():(W/run/'STOP').write_text('User stopped training.',encoding='utf-8')
    time.sleep(2)
report('rollback_round_completed' if child.returncode==0 else 'failed',exit_code=child.returncode)
