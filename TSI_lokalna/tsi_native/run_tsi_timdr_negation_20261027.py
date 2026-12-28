"""Advance only from verified reading; preserve it while teaching NOT."""
import hashlib,json,os,subprocess,sys,time
from pathlib import Path

W=Path(__file__).resolve().parent;state=W/'CIAGLY_TRENING_TSI.json';stop=W/'STOP_CIAGLEGO_TRENINGU_TSI'
assert not stop.exists()
prior=W/'tsi-timdr-identity-20261027-v1';source=prior/'passed-foundation.pt'
assessment=json.loads((prior/'foundation-assessment.json').read_text(encoding='utf-8'))
held=json.loads((prior/'held-assessment.json').read_text(encoding='utf-8'))
assert source.exists() and assessment['qualified'] and assessment['correct']==60 and held['correct']==9
active=dict(checkpoint=str(source.relative_to(W)),sha256=hashlib.sha256(source.read_bytes()).hexdigest(),
    format='tsi_clean_core_v1',encoder='TIMDR-inspired four-stream information encoder',
    decoder='classical causal Transformer',parameters=17982624,qualified_scope='value_reading',
    dev_correct=60,dev_total=60,held_correct=9,held_total=9,production_applications_changed=False)
(W/'TSI_CLEAN_ACTIVE.json').write_text(json.dumps(active,ensure_ascii=False,indent=2),encoding='utf-8')
record=dict(status='starting_negation',current_run='tsi-timdr-negation-20261027-v1',
    previous_run=prior.name,controller_pid=os.getpid(),round_number=1,from_scratch=True,
    continuation_of_clean_model=True,current_focus='NOT_with_BUF_replay',timdr_encoder=True,
    old_weights_loaded=False,source_roles_S1_S2=False,fixed_logic_and_set_rules=True,
    exact_mathematics=True,foundation_basics=True,association_lessons_enabled=False,
    larger_sets_enabled=False,balanced_classes=True,production_changed=False,
    continuous_until_stop=False,stop_marker=stop.name,qualified_reading_checkpoint=str(source.relative_to(W)),
    qualification_requires='120/120 dev including 60/60 previous reading, AND 18/18 held')
def report(status,**extra):
    record.update(status=status,**extra);state.write_text(json.dumps(record,ensure_ascii=False,indent=2),encoding='utf-8')
    print(json.dumps(record,ensure_ascii=False),flush=True)
report('starting_negation')
child=subprocess.Popen([sys.executable,'-X','utf8','-B',str(W/'train_tsi_clean_20261027.py'),
    '--run',record['current_run'],'--resume',str(source),'--identity-first','--identity-contrastive','--timdr','--negation'],cwd=W)
observer=subprocess.Popen([sys.executable,'-X','utf8','-B',str(W/'tsi_clean_error_report.py'),'--run',record['current_run'],'--watch'],cwd=W)
report('training_negation',training_pid=child.pid)
while child.poll() is None:
    if stop.exists() and (W/record['current_run']).exists():(W/record['current_run']/'STOP').write_text('User stopped negation teaching.',encoding='utf-8')
    time.sleep(2)
report('negation_round_completed' if child.returncode==0 else 'failed',exit_code=child.returncode)
if child.returncode==0 and not stop.exists():
    run=W/record['current_run'];candidate=run/'passed-foundation.pt'
    if candidate.exists():
        checked=json.loads((run/'foundation-assessment.json').read_text(encoding='utf-8'))
        held=json.loads((run/'held-assessment.json').read_text(encoding='utf-8'))
        assert checked['qualified'] and checked['correct']==120 and held['correct']==18
        active.update(checkpoint=str(candidate.relative_to(W)),sha256=hashlib.sha256(candidate.read_bytes()).hexdigest(),
            qualified_scope='value_reading_and_negation',dev_correct=120,dev_total=120,held_correct=18,held_total=18)
        (W/'TSI_CLEAN_ACTIVE.json').write_text(json.dumps(active,ensure_ascii=False,indent=2),encoding='utf-8')
        report('negation_qualified')
    else:report('negation_not_qualified_reading_checkpoint_preserved')
