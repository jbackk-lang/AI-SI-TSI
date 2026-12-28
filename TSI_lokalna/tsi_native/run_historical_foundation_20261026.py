"""Launch the clean rule-first experiment after preserving the prior run."""
import hashlib,json,os,subprocess,sys,time
from pathlib import Path
import psutil

W=Path(__file__).resolve().parent;state=W/'CIAGLY_TRENING_TSI.json';stop=W/'STOP_CIAGLEGO_TRENINGU_TSI'
reason='User requested weights from before association training; preserve current run.'
assert stop.read_text(encoding='utf-8-sig').strip()==reason
old=json.loads(state.read_text(encoding='utf-8'))
assert old['current_run']=='integrated-foundation-20261026-v1'
archive=W/old['current_run']/'latest-training.pt'
assert archive.exists(),'Preserve the outgoing model first'
try:
    job=psutil.Process(old['training_pid']);command=' '.join(job.cmdline())
    assert 'train_evidence_generator_20261026.py' in command and old['current_run'] in command
    for child in job.children(recursive=True):child.terminate()
    job.terminate()
except psutil.NoSuchProcess:pass
deadline=time.monotonic()+45
while psutil.pid_exists(old['controller_pid']) and time.monotonic()<deadline:time.sleep(1)
assert not psutil.pid_exists(old['controller_pid'])
source=W/'historical-foundation-20261026-v1/seed.pt'
provenance=json.loads(source.with_name('reconstruction.json').read_text(encoding='utf-8'))
assert provenance['full_reload_identical'] and provenance['frozen_schema_tensors_unchanged']
assert hashlib.sha256(source.read_bytes()).hexdigest()==provenance['sha256']
assert stop.read_text(encoding='utf-8-sig').strip()==reason
stop.unlink()
record=dict(status='starting_historical_foundation',current_run='historical-foundation-training-20261026-v1',
    previous_run=old['current_run'],controller_pid=os.getpid(),round_number=1,
    restored_working_step=0,historical_source_date='2026-10-18',clean_reconstruction=True,
    historical_tensors_restored=162,later_components_initialized_fresh=True,optimizer_reset=True,
    fixed_logic_and_set_rules=True,foundation_basics=True,larger_sets_enabled=False,
    association_lessons_enabled=False,balanced_classes=True,production_changed=False,
    continuous_until_stop=False,stop_marker=stop.name,preserved_current_checkpoint=str(archive.relative_to(W)))
def report(status,**extra):
    record.update(status=status,**extra)
    state.write_text(json.dumps(record,ensure_ascii=False,indent=2),encoding='utf-8')
    (W/'CZYSTA_PROBA_REGUL_TSI_20261026.json').write_text(json.dumps(record,ensure_ascii=False,indent=2),encoding='utf-8')
    print(json.dumps(record,ensure_ascii=False),flush=True)
report('starting_historical_foundation')
child=subprocess.Popen([sys.executable,'-X','utf8','-B',str(W/'train_historical_foundation_20261026.py')],cwd=W)
report('training_historical_foundation',training_pid=child.pid)
while child.poll() is None:
    if stop.exists() and (W/record['current_run']).exists():(W/record['current_run']/'STOP').write_text('User stopped clean foundation training.',encoding='utf-8')
    time.sleep(2)
report('historical_foundation_completed' if child.returncode==0 else 'failed',exit_code=child.returncode)
