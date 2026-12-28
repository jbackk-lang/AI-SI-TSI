"""Register actual trained checkpoint without confusing research use with deployment."""
from pathlib import Path
import json, hashlib
W=Path(__file__).resolve().parent
R=W/'hinted-reference-rehearsal-20261023-v1'
report=json.loads((R/'report.json').read_text(encoding='utf-8'))
registry=json.loads((W/'MODEL_FOR_NEXT_TESTS.json').read_text(encoding='utf-8'))
latest=R/'snapshot-24.pt'
selected=R/'candidate.pt'
def record(path, qualified):
    return {'checkpoint':str(path.relative_to(W)), 'sha256':hashlib.sha256(path.read_bytes()).hexdigest(),
            'qualified_on_protected_48':qualified, 'purpose':'Research tests only; not an application deployment'}
latest_guard=next(x for x in report['snapshots_checked'] if x['step']==24)
registry['latest_trained']=record(latest, latest_guard['accepted'])
if report['selected_step']:
    registry['accepted']=record(selected,True)
registry['default_for_subsequent_research_tests']='latest_trained'
registry['selected_step']=report['selected_step']
correct=sum(r['correct'] for r in json.loads((R/'after-logic.json').read_text(encoding='utf-8')))
registry['qualification']={'protected_48':bool(report['selected_step']),
  'logic_reference_reading_correct':correct,'logic_reference_reading_total':69,
  'written_rule_hint_at_training':True,'written_rule_hint_at_evaluation':False,
  'verified_table_at_evaluation':True,'application_replacement_qualified':bool(report['selected_step']) and correct==69,
  'application_deployed':False}
(W/'MODEL_FOR_NEXT_TESTS.json').write_text(json.dumps(registry,ensure_ascii=False,indent=2),encoding='utf-8')
(R/'qualification.json').write_text(json.dumps(registry['qualification'],ensure_ascii=False,indent=2),encoding='utf-8')
print(json.dumps(registry,ensure_ascii=False))
