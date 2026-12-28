"""Register the completed replay only after verifying saved evaluations and hashes."""
from pathlib import Path
import json,hashlib
W=Path(__file__).resolve().parent
R=W/'chronological-replay-20261023-v1'
def read(p):return json.loads(p.read_text(encoding='utf-8'))
def write(p,v):p.write_text(json.dumps(v,ensure_ascii=False,indent=2),encoding='utf-8')
report=read(R/'report.json');checks=report['checks']
assert checks and report['original_weights_unchanged']
registry=W/'MODEL_FOR_NEXT_TESTS.json';m=read(registry)
assert m['accepted']['sha256']==report['parent_sha256']
backup=W/'MODEL_BEFORE_CHRONOLOGICAL_REPLAY_20261023.json'
assert not backup.exists(),'Already qualified'
for c in checks:
    stage=c['stage'];p=R/f'stage-{stage}.pt'
    assert hashlib.sha256(p.read_bytes()).hexdigest()==c['checkpoint_sha256']
    for kind,total,correct in [('protected',c['protected_total'],c['protected_correct']),('logic',69,c['logic_correct'])]:
        rows=read(R/f'{kind}-stage-{stage}.json')
        assert len(rows)==total and sum(bool(r['correct']) for r in rows)==correct
    assert c['no_regression']==(c['protected_correct']==c['protected_total'])
last=checks[-1]
latest=dict(checkpoint=str((R/f"stage-{last['stage']}.pt").relative_to(W)),
    sha256=last['checkpoint_sha256'],qualified_on_protected_48=last['original_48_correct']==48,
    purpose='Chronological rehearsal, research only; not application deployment',validation=last,
    parameters=23018523,decoder_layers=12)
selected=report['best_stage']
if selected is not None:
    c=next(c for c in checks if c['stage']==selected)
    assert c['no_regression'] and c['logic_correct']>=47 and c['hours_correct']>=13
    assert (c['logic_correct'],c['hours_correct'])>(47,13)
    m['accepted']={**latest,'checkpoint':str((R/f'stage-{selected}.pt').relative_to(W)),
        'sha256':c['checkpoint_sha256'],'validation':c}
    m['selected_step']=c['updates']
    m['qualification']=dict(accepted_for_research=True,application_deployed=False,
        application_replacement_qualified=False,performance_improvement_claimed=True,
        protected_count=c['protected_total'],protected_correct=c['protected_correct'])
m['latest_trained']=latest
m['last_training_qualification']=dict(accepted_for_research=selected is not None,
    selected_stage=selected,parent_retained=selected is None,checks=checks,
    application_deployed=False,internet_training=False)
backup.write_bytes(registry.read_bytes());write(registry,m)
result=dict(selected_stage=selected,parent_retained=selected is None,
    accepted_sha256=m['accepted']['sha256'],latest_trained_sha256=latest['sha256'],
    application_deployed=False)
write(R/'qualification.json',result);print(json.dumps(result))
