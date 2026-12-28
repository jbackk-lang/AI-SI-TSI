"""Return to the earliest integrated accepted seed, then learn prerequisites."""
import hashlib,json,os,subprocess,sys,time
from pathlib import Path
import psutil

W=Path(__file__).resolve().parent
state=W/'CIAGLY_TRENING_TSI.json';stop=W/'STOP_CIAGLEGO_TRENINGU_TSI'
reason='User requested rollback to the earliest integrated foundation weights.'
assert stop.read_text(encoding='utf-8-sig').strip()==reason
old=json.loads(state.read_text(encoding='utf-8'))
assert old['current_run']=='integrated-rollback-rules-20261026-v2'
old_run=W/old['current_run'];archive=old_run/'latest-training.pt'
deadline=time.monotonic()+120
while not archive.exists() and time.monotonic()<deadline:time.sleep(1)
assert archive.exists(),'Save the outgoing working weights before reset'
try:
    job=psutil.Process(old['training_pid'])
    command=' '.join(job.cmdline())
    assert 'train_evidence_generator_20261026.py' in command and old['current_run'] in command
    for child in job.children(recursive=True):child.terminate()
    job.terminate()
except psutil.NoSuchProcess:pass
deadline=time.monotonic()+45
while psutil.pid_exists(old['controller_pid']) and time.monotonic()<deadline:time.sleep(1)
assert not psutil.pid_exists(old['controller_pid']),'Previous controller still running'

import torch
torch.set_num_threads(1)
source=W/'integrated-evidence-20261026-v1/accepted-seed.pt'
cp=torch.load(source,map_location='cpu',weights_only=True)
assert cp['format']=='tsi_integrated_evidence_v1' and cp['step']==238
assert not any(k in cp for k in ('optimizer','legacy_optimizer'))
source_sha=hashlib.sha256(source.read_bytes()).hexdigest()
assert source_sha=='02b436d32ffff390810ebea56b29efb9a4442ec66e237da216babd0641583434'
del cp
assert stop.read_text(encoding='utf-8-sig').strip()==reason
stop.unlink()
run='integrated-foundation-20261026-v1'
assert not (W/run).exists()
record=dict(status='starting_foundation_training',current_run=run,previous_run=old_run.name,
            controller_pid=os.getpid(),round_number=1,production_changed=False,
            continuous_until_stop=False,balanced_classes=True,stop_marker=stop.name,
            restored_working_step=238,whole_model_restored=True,optimizer_reset=True,
            fixed_logic_and_set_rules=True,foundation_basics=True,larger_sets_enabled=False,
            checkpoint=str(source.relative_to(W)),checkpoint_sha256=source_sha,
            preserved_current_checkpoint=str(archive.relative_to(W)))
def report(status,**extra):
    record.update(status=status,**extra)
    state.write_text(json.dumps(record,ensure_ascii=False,indent=2),encoding='utf-8')
    (W/'POWROT_DO_PODSTAW_TSI_20261026.json').write_text(json.dumps(record,ensure_ascii=False,indent=2),encoding='utf-8')
    print(json.dumps(record,ensure_ascii=False),flush=True)
report('starting_foundation_training')
command=[sys.executable,'-X','utf8','-B',str(W/'train_evidence_generator_20261026.py'),
         '--run',run,'--integrated','--resume',str(source),'--accepted-reference',str(source),
         '--baseline-cache',str(old_run),'--logic-lessons','--balanced-logic','--set-relations',
         '--foundation-basics','--seconds','1800','--steps','80','--calibration-steps','0',
         '--reader-lr','0.000001','--encoder-lr','0.0000001','--pause-every','10',
         '--pause-seconds','3','--consolidation-every','10','--consolidation-updates','2']
child=subprocess.Popen(command,cwd=W)
report('training_from_foundation',training_pid=child.pid)
while child.poll() is None:
    if stop.exists() and (W/run).exists():(W/run/'STOP').write_text('User stopped foundation training.',encoding='utf-8')
    time.sleep(2)
report('foundation_round_completed' if child.returncode==0 else 'failed',exit_code=child.returncode)
