"""Start the fully fresh TSI foundation and retain all older attempts."""
import json,os,subprocess,sys,time
from pathlib import Path
import psutil

W=Path(__file__).resolve().parent;state=W/'CIAGLY_TRENING_TSI.json';stop=W/'STOP_CIAGLEGO_TRENINGU_TSI'
reason='User requested a completely new core with no old learned weights or S1/S2.'
assert stop.read_text(encoding='utf-8-sig').strip()==reason
old=json.loads(state.read_text(encoding='utf-8'));assert old['current_run']=='historical-foundation-training-20261026-v1'
archive=W/old['current_run']/'latest-training.pt';assert archive.exists()
try:
    job=psutil.Process(old['training_pid']);command=' '.join(job.cmdline())
    assert 'train_historical_foundation_20261026.py' in command
    for child in job.children(recursive=True):child.terminate()
    job.terminate()
except psutil.NoSuchProcess:pass
deadline=time.monotonic()+45
while psutil.pid_exists(old['controller_pid']) and time.monotonic()<deadline:time.sleep(1)
assert not psutil.pid_exists(old['controller_pid'])
assert stop.read_text(encoding='utf-8-sig').strip()==reason
stop.unlink()
record=dict(status='starting_fully_new_core',current_run='tsi-clean-training-20261027-v1',
    previous_run=old['current_run'],controller_pid=os.getpid(),round_number=1,
    from_scratch=True,old_weights_loaded=False,old_tokenizer_loaded=False,source_roles_S1_S2=False,
    fixed_logic_and_set_rules=True,exact_mathematics=True,foundation_basics=True,
    association_lessons_enabled=False,larger_sets_enabled=False,balanced_classes=True,
    production_changed=False,continuous_until_stop=False,stop_marker=stop.name,
    preserved_previous_checkpoint=str(archive.relative_to(W)))
def report(status,**extra):
    record.update(status=status,**extra)
    state.write_text(json.dumps(record,ensure_ascii=False,indent=2),encoding='utf-8')
    (W/'NOWY_RDZEN_TSI_20261027.json').write_text(json.dumps(record,ensure_ascii=False,indent=2),encoding='utf-8')
    print(json.dumps(record,ensure_ascii=False),flush=True)
report('starting_fully_new_core')
child=subprocess.Popen([sys.executable,'-X','utf8','-B',str(W/'train_tsi_clean_20261027.py')],cwd=W)
report('training_fully_new_core',training_pid=child.pid)
while child.poll() is None:
    if stop.exists() and (W/record['current_run']).exists():(W/record['current_run']/'STOP').write_text('User stopped the new core training.',encoding='utf-8')
    time.sleep(2)
report('new_core_round_completed' if child.returncode==0 else 'failed',exit_code=child.returncode)
