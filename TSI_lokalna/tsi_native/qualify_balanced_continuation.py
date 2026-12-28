"""Verify continuation results before recording any new research checkpoint."""
from pathlib import Path
import json,hashlib
W=Path(__file__).resolve().parent;R=W/'balanced-continuation-20261023-v1'
def read(p):return json.loads(p.read_text(encoding='utf-8'))
def write(p,v):p.write_text(json.dumps(v,ensure_ascii=False,indent=2),encoding='utf-8')
report=read(R/'report.json');checks=report['checks'];assert report['original_weights_unchanged']
path=W/'MODEL_FOR_NEXT_TESTS.json';m=read(path)
assert m['latest_trained']['sha256']==report['parent_sha256']
for c in checks:
    step=c['step'];p=R/f'snapshot-{step}.pt'
    assert hashlib.sha256(p.read_bytes()).hexdigest()==c['checkpoint_sha256']
    for kind,field,total in [('protected','protected_correct',c['protected_total']),('logic','logic_correct',69),('hours','hours_correct',40)]:
        rows=read(R/f'{kind}-{step}.json')
        assert len(rows)==total and sum(bool(r['correct']) for r in rows)==c[field]
    assert c['no_regression']==(c['protected_correct']==c['protected_total'])
def record(c):return dict(checkpoint=str((R/f"snapshot-{c['step']}.pt").relative_to(W)),
    sha256=c['checkpoint_sha256'],qualified_on_protected_48=c['original_48_correct']==48,
    purpose='Continued rehearsal; research checkpoint only',validation=c,parameters=23018523,decoder_layers=12)
qualified=[c for c in checks if c['no_regression'] and c['logic_correct']>=47 and c['hours_correct']>=15]
best=max(qualified,key=lambda c:(c['logic_correct'],c['hours_correct'])) if qualified else None
backup=W/'MODEL_BEFORE_BALANCED_CONTINUATION_20261023.json';assert not backup.exists()
backup.write_bytes(path.read_bytes())
m['latest_trained']=record(checks[-1])
if best:
    m['accepted']=record(best);m['selected_step']=best['step']
    m['qualification']=dict(accepted_for_research=True,application_replacement_qualified=False,application_deployed=False,
        protected_correct=best['protected_correct'],protected_total=best['protected_total'])
m['last_training_qualification']=dict(accepted_for_research=best is not None,checks=checks,
    accepted_sha256=m['accepted']['sha256'],application_deployed=False)
write(path,m)
result=dict(selected_step=best['step'] if best else None,accepted_changed=best is not None,
    accepted_sha256=m['accepted']['sha256'],latest_sha256=m['latest_trained']['sha256'],application_deployed=False)
write(R/'qualification.json',result);print(json.dumps(result))
