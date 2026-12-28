"""Prerequisite-controlled school curriculum; no advanced topic shortcuts."""
import hashlib,json,os,subprocess,sys,time
from pathlib import Path
import psutil
from tsi_clean_curriculum import build_binary_curriculum

W=Path(__file__).resolve().parent;state=W/'CIAGLY_TRENING_TSI.json';stop=W/'STOP_CIAGLEGO_TRENINGU_TSI'
reason='Switch to binary prerequisites before further ternary negation.'
assert stop.read_text(encoding='utf-8-sig').strip()==reason
old=json.loads(state.read_text(encoding='utf-8'));assert old['current_run']=='tsi-timdr-negation-20261027-v1'
assert (W/old['current_run']/'latest-training.pt').exists()
deadline=time.monotonic()+45
while psutil.pid_exists(old['controller_pid']) and time.monotonic()<deadline:time.sleep(1)
if psutil.pid_exists(old['controller_pid']):
    job=psutil.Process(old['training_pid']);command=' '.join(job.cmdline())
    assert 'train_tsi_clean_20261027.py' in command and old['current_run'] in command
    for child in job.children(recursive=True):child.terminate()
    job.terminate()
    deadline=time.monotonic()+20
    while psutil.pid_exists(old['controller_pid']) and time.monotonic()<deadline:time.sleep(1)
assert not psutil.pid_exists(old['controller_pid'])
assert stop.read_text(encoding='utf-8-sig').strip()==reason
stop.unlink()
source=W/'tsi-timdr-identity-20261027-v1/passed-foundation.pt'
assert source.exists()
program=dict(version=1,current_level='podstawy',
    method='prerequisites, independent checks, rehearsal, frozen rules, complete supported truth tables',
    evidence='https://icml.cc/2009/papers/119.pdf',
    levels=[
      dict(name='Dziecko — podstawy',topics=['symbole i ich znaczenie','odczyt T/F','negacja dwustanowa','AND i OR','pozostałe bramki dwustanowe','proste słowa i polecenia','liczenie','kolejność działań','proste zdania i fakty']),
      dict(name='Młodzież — rozwijanie zależności',topics=['kontekst i zdania złożone','logika T/F/U','relacje zbiorów','ułamki i jednostki','geometria','równania i funkcje','trygonometria']),
      dict(name='Student — wnioskowanie formalne',topics=['dowody i kwantyfikatory','macierze i algebra liniowa','granice i pochodne','całki','optymalizacja','fizyka i sygnały'])],
    milestones={name:dict(status='locked',prerequisite='reading_TFU' if i==0 else list(('reading','not','and_or','gates'))[i-1]) for i,name in enumerate(('reading','not','and_or','gates'))},
    reading_TFU=dict(status='passed',dev='60/60',held='9/9'),
    advancement_requires='100% current dev, 100% held, 100% retained earlier controls',
    later_topics_locked=True,advanced_lesson_banks_ready=False)
registry=W/'PROGRAM_NAUCZANIA_TSI_20261027.json'
record=dict(status='starting_school_curriculum',current_run='',previous_run=old['current_run'],
    controller_pid=os.getpid(),round_number=0,from_scratch=True,continuation_of_clean_model=True,
    timdr_encoder=True,old_weights_loaded=False,source_roles_S1_S2=False,
    fixed_logic_and_set_rules=True,exact_mathematics=True,foundation_basics=True,
    association_lessons_enabled=False,larger_sets_enabled=False,balanced_classes=True,
    production_changed=False,continuous_until_stop=False,stop_marker=stop.name)
def report(status,**extra):
    record.update(status=status,**extra)
    state.write_text(json.dumps(record,ensure_ascii=False,indent=2),encoding='utf-8')
    registry.write_text(json.dumps(program,ensure_ascii=False,indent=2),encoding='utf-8')
    print(json.dumps(record,ensure_ascii=False),flush=True)

for stage in ('reading','not','and_or','gates'):
    if stop.exists():report('stopped_by_user');break
    program['current_topic']='binary_'+stage;program['milestones'][stage]['status']='training'
    data=build_binary_curriculum(stage,True)
    passed=False;best_score=-1;stalled=0
    for attempt in range(1,4):
        if stop.exists():break
        run=f'tsi-school-binary-{stage.replace("_","-")}-20261027-r{attempt}'
        assert not (W/run).exists()
        record.update(current_run=run,current_focus='binary_'+stage,binary_stage=stage,
            round_number=attempt,qualification_requires=f"{len(data['dev'])}/{len(data['dev'])} dev AND {len(data['held'])}/{len(data['held'])} held")
        report('starting_binary_prerequisite')
        command=[sys.executable,'-X','utf8','-B',str(W/'train_tsi_clean_20261027.py'),
            '--run',run,'--resume',str(source),'--identity-first','--identity-contrastive','--timdr','--binary-stage',stage]
        child=subprocess.Popen(command,cwd=W)
        observer=subprocess.Popen([sys.executable,'-X','utf8','-B',str(W/'tsi_clean_error_report.py'),'--run',run,'--watch'],cwd=W)
        report('training_binary_prerequisite',training_pid=child.pid)
        while child.poll() is None:
            if stop.exists() and (W/run).exists():(W/run/'STOP').write_text('User stopped school curriculum.',encoding='utf-8')
            time.sleep(2)
        if child.returncode:report('failed',exit_code=child.returncode);raise SystemExit(child.returncode)
        if stop.exists():break
        folder=W/run;result=json.loads((folder/'result.json').read_text(encoding='utf-8'))
        candidate=folder/'passed-foundation.pt'
        if candidate.exists():
            checked=json.loads((folder/'foundation-assessment.json').read_text(encoding='utf-8'))
            held=json.loads((folder/'held-assessment.json').read_text(encoding='utf-8'))
            assert checked['qualified'] and checked['correct']==len(data['dev']) and held['correct']==len(data['held'])
            assert checked['previous_identity_retained']
            source=candidate;passed=True
            program['milestones'][stage]=dict(status='passed',run=run,dev_correct=checked['correct'],dev_total=checked['total'],held_correct=held['correct'],held_total=held['total'])
            active=json.loads((W/'TSI_CLEAN_ACTIVE.json').read_text(encoding='utf-8'))
            active.update(checkpoint=str(source.relative_to(W)),sha256=hashlib.sha256(source.read_bytes()).hexdigest(),
                qualified_scope='binary_'+stage+'_and_previous_controls',dev_correct=checked['correct'],dev_total=checked['total'],held_correct=held['correct'],held_total=held['total'])
            (W/'TSI_CLEAN_ACTIVE.json').write_text(json.dumps(active,ensure_ascii=False,indent=2),encoding='utf-8')
            report('binary_prerequisite_passed',stage=stage);break
        score=result['best_dev_correct']
        if score>best_score:best_score=score;source=folder/'best-working.pt';stalled=0
        else:stalled+=1
        report('binary_prerequisite_requires_rehearsal',stage=stage,best_correct=best_score,total=len(data['dev']),stalled_rounds=stalled)
    if not passed:
        program['milestones'][stage]['status']='not_yet_passed'
        report('stopped_by_user' if stop.exists() else 'needs_attention_prerequisite_not_passed');break
else:
    program['binary_foundations_passed']=True
    program['current_topic']='next_prerequisite_lesson_bank'
    report('binary_foundations_passed_later_topics_still_locked')
