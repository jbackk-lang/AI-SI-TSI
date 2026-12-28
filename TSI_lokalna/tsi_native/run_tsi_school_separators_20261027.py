"""Resume school prerequisites with topic-balanced retention at every update."""
import hashlib,json,os,subprocess,sys,time
from pathlib import Path
import psutil

W=Path(__file__).resolve().parent
state=W/'CIAGLY_TRENING_TSI.json'
registry=W/'PROGRAM_NAUCZANIA_TSI_20261027.json'
stop=W/'STOP_CIAGLEGO_TRENINGU_TSI'
old=json.loads(state.read_text(encoding='utf-8'))
assert old['status']=='needs_attention_prerequisite_not_passed'
for pid in (old.get('controller_pid'),old.get('training_pid')):
    if pid and psutil.pid_exists(pid):
        command=' '.join(psutil.Process(pid).cmdline())
        assert not ('tsi_school' in command or 'train_tsi_clean_20261027.py' in command),'Previous training still active'
assert not stop.exists()
program=json.loads(registry.read_text(encoding='utf-8'))
active=json.loads((W/'TSI_CLEAN_ACTIVE.json').read_text(encoding='utf-8'))
source=W/active['checkpoint']
assert hashlib.sha256(source.read_bytes()).hexdigest()==active['sha256']
assert active['qualified_scope']=='binary_not_and_previous_controls'
source=W/'tsi-school-single-and-20261027-r2/latest-training.pt'
assert source.exists()
record={**old,'controller_pid':os.getpid(),'previous_run':old['current_run'],
    'topic_rehearsal_every_step':True,'learning_rate':.00005,
    'production_changed':False,'training_pid':None,'training_separator_variants':True}

def report(status,**extra):
    record.update(status=status,**extra)
    state.write_text(json.dumps(record,ensure_ascii=False,indent=2),encoding='utf-8')
    registry.write_text(json.dumps(program,ensure_ascii=False,indent=2),encoding='utf-8')
    print(json.dumps(record,ensure_ascii=False),flush=True)

program['milestones']['and']=dict(status='locked',prerequisite='not')
program['milestones']['or']=dict(status='locked',prerequisite='and')
for stage in ('and','or'):
    if stop.exists():report('stopped_by_user');break
    program['current_topic']='binary_'+stage
    program['milestones'][stage]['status']='training'
    passed=False
    for attempt in range(1,3):
        if stop.exists():break
        run=f'tsi-school-separators-{stage}-20261027-r{attempt}'
        assert not (W/run).exists()
        report('starting_binary_prerequisite',current_run=run,current_focus='binary_'+stage,
            binary_stage=stage,stage=stage,round_number=attempt,
            qualification_requires='100% dev and held, including all earlier controls')
        child=subprocess.Popen([sys.executable,'-X','utf8','-B',str(W/'train_tsi_clean_20261027.py'),
            '--run',run,'--resume',str(source),'--identity-first','--identity-contrastive',
            '--timdr','--binary-stage',stage,'--topic-rehearsal','--whitespace-rehearsal','--learning-rate','0.00005'],cwd=W)
        observer=subprocess.Popen([sys.executable,'-X','utf8','-B',str(W/'tsi_clean_error_report.py'),
            '--run',run,'--watch'],cwd=W)
        report('training_binary_prerequisite',training_pid=child.pid)
        while child.poll() is None:
            if stop.exists() and (W/run).exists():
                (W/run/'STOP').write_text('User stopped training.',encoding='utf-8')
            time.sleep(2)
        if child.returncode:
            report('failed',exit_code=child.returncode);raise SystemExit(child.returncode)
        if stop.exists():break
        folder=W/run
        result=json.loads((folder/'result.json').read_text(encoding='utf-8'))
        if result.get('stopped_reason')=='earlier_prerequisite_regression':
            program['milestones'][stage]['status']='blocked_by_retention_regression'
            report('stopped_on_regression_qualified_weights_retained')
            raise SystemExit(0)
        if (folder/'passed-foundation.pt').exists():
            dev=json.loads((folder/'foundation-assessment.json').read_text(encoding='utf-8'))
            held=json.loads((folder/'held-assessment.json').read_text(encoding='utf-8'))
            assert dev['qualified'] and dev['correct']==dev['total'] and held['correct']==held['total']
            assert dev['previous_identity_retained']
            source=folder/'passed-foundation.pt';passed=True
            program['milestones'][stage]=dict(status='passed',run=run,
                dev_correct=dev['correct'],dev_total=dev['total'],held_correct=held['correct'],held_total=held['total'])
            active.update(checkpoint=str(source.relative_to(W)),
                sha256=hashlib.sha256(source.read_bytes()).hexdigest(),qualified_scope='binary_'+stage+'_and_previous_controls',
                dev_correct=dev['correct'],dev_total=dev['total'],held_correct=held['correct'],held_total=held['total'])
            (W/'TSI_CLEAN_ACTIVE.json').write_text(json.dumps(active,ensure_ascii=False,indent=2),encoding='utf-8')
            report('binary_prerequisite_passed');break
        # Rehearse from latest working weights; never replace the qualified pointer.
        source=folder/'latest-training.pt'
        report('binary_prerequisite_requires_rehearsal')
    if not passed:
        program['milestones'][stage]['status']='not_yet_passed'
        report('stopped_by_user' if stop.exists() else 'needs_attention_prerequisite_not_passed');break
else:
    program['single_and_or_passed']=True
    program['current_topic']='next_prerequisite_lesson_bank'
    report('single_and_or_passed_next_operator_requires_lesson')
