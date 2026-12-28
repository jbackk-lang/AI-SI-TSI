"""Continue only value reading, then compare mathematical notation."""
import json,os,subprocess,sys,time
from pathlib import Path

W=Path(__file__).resolve().parent;state=W/'CIAGLY_TRENING_TSI.json';stop=W/'STOP_CIAGLEGO_TRENINGU_TSI'
assert not stop.exists(),'Respect an outstanding user stop request'
prior=W/'tsi-clean-training-20261027-v1'
assert (prior/'result.json').exists() and (prior/'latest-training.pt').exists()
record=dict(status='starting_identity_rehearsal',current_run='tsi-clean-identity-20261027-v1',
    previous_run=prior.name,controller_pid=os.getpid(),round_number=1,from_scratch=True,
    continuation_of_clean_model=True,current_focus='BUF_read_only',next_diagnostic='paired_mathematical_notation',
    old_weights_loaded=False,source_roles_S1_S2=False,fixed_logic_and_set_rules=True,
    exact_mathematics=True,foundation_basics=True,association_lessons_enabled=False,
    larger_sets_enabled=False,balanced_classes=True,production_changed=False,
    continuous_until_stop=False,stop_marker=stop.name)
def report(status,**extra):
    record.update(status=status,**extra);state.write_text(json.dumps(record,ensure_ascii=False,indent=2),encoding='utf-8')
    print(json.dumps(record,ensure_ascii=False),flush=True)
report('starting_identity_rehearsal')
child=subprocess.Popen([sys.executable,'-X','utf8','-B',str(W/'train_tsi_clean_20261027.py'),
    '--run',record['current_run'],'--resume',str(prior/'latest-training.pt'),'--identity-first'],cwd=W)
observer=subprocess.Popen([sys.executable,'-X','utf8','-B',str(W/'tsi_clean_error_report.py'),'--run',record['current_run'],'--watch'],cwd=W)
report('training_identity_rehearsal',training_pid=child.pid)
while child.poll() is None:
    if stop.exists() and (W/record['current_run']).exists():(W/record['current_run']/'STOP').write_text('User stopped value-reading rehearsal.',encoding='utf-8')
    time.sleep(2)
report('identity_round_completed' if child.returncode==0 else 'failed',exit_code=child.returncode)
if child.returncode==0 and not stop.exists():
    comparison=subprocess.Popen([sys.executable,'-X','utf8','-B',str(W/'compare_tsi_clean_notation.py'),'--run',record['current_run']],cwd=W)
    report('comparing_mathematical_notation',comparison_pid=comparison.pid)
    comparison.wait()
    report('identity_and_notation_completed' if comparison.returncode==0 else 'notation_comparison_failed',comparison_exit_code=comparison.returncode)
