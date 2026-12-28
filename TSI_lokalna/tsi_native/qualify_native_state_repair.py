"""Publish only measured local research results, never deploy application weights."""
from pathlib import Path
import json, hashlib, shutil, sys
W=Path(__file__).resolve().parent
name=sys.argv[1] if len(sys.argv)>1 else 'native-state-repair-20261023-v1'
assert name in ('native-state-repair-20261023-v1','native-state-repair-balanced-20261023-v2')
R=W/name
report=json.loads((R/'report.json').read_text(encoding='utf-8'))
registry=json.loads((W/'MODEL_FOR_NEXT_TESTS.json').read_text(encoding='utf-8'))
protocol=json.loads((R/'protocol.json').read_text(encoding='utf-8'))
assert registry['accepted']['sha256']==protocol['parent_sha256'],'Parent changed during experiment'
def load(name):return json.loads((R/name).read_text(encoding='utf-8'))
validated=[]
for check in report['checks']:
    step=check['step']; protected=load(f'protected-{step}.json'); logic=load(f'logic-{step}.json')
    generic=load(f'generic-{step}.json'); times=load(f'time-{step}.json')
    assert len(protected)==98 and len(logic)==69 and len(generic)==6 and len(times)==16
    assert check['protected_correct']==sum(r['correct'] for r in protected)
    assert check['logic_correct']==sum(r['correct'] for r in logic)
    ok=all(r['correct'] for r in protected) and sum(r['correct'] for r in logic)>47
    assert ok==check['accepted']
    validated.append((check,ok))
selected=next((c for c,ok in validated if ok),None)
def record(check):
    path=R/f"snapshot-{check['step']}.pt"
    return dict(checkpoint=str(path.relative_to(W)),sha256=hashlib.sha256(path.read_bytes()).hexdigest(),
        qualified_on_protected_48=all(r['correct'] for r in load(f"protected-{check['step']}.json")[:48]),
        purpose='Research tests only; not an application deployment',validation=check)
latest=max(report['checks'],key=lambda c:c['step'])
registry['latest_trained']=record(latest)
qualification=dict(accepted_for_research=selected is not None,
    selected_step=selected['step'] if selected else 0,
    application_replacement_qualified=False,application_deployed=False,
    checks=report['checks'],protected_count=98,
    reference_logic_is_source_reading=True,reference_output_substitution=False,
    temporal_curriculum_prepared_but_not_trained=True)
registry['last_training_qualification']=qualification
if selected:
    registry['accepted']=record(selected)
    registry['selected_step']=selected['step'];registry['qualification']=qualification
    shutil.copyfile(R/f"snapshot-{selected['step']}.pt",R/'candidate.pt')
registry['default_for_subsequent_research_tests']='accepted'
temp=W/'MODEL_FOR_NEXT_TESTS.json.tmp'
temp.write_text(json.dumps(registry,ensure_ascii=False,indent=2),encoding='utf-8');temp.replace(W/'MODEL_FOR_NEXT_TESTS.json')
(R/'qualification.json').write_text(json.dumps(qualification,ensure_ascii=False,indent=2),encoding='utf-8')
print(json.dumps(qualification,ensure_ascii=False))
