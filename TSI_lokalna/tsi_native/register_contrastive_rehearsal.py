from pathlib import Path
import json,hashlib
W=Path(__file__).resolve().parent; R=W/'contrastive-reference-rehearsal-20261023-v1'
report=json.loads((R/'report.json').read_text(encoding='utf-8'))
rows=json.loads((R/'after-logic.json').read_text(encoding='utf-8'))
registry=json.loads((W/'MODEL_FOR_NEXT_TESTS.json').read_text(encoding='utf-8'))
correct=sum(r['correct'] for r in rows)
def record(path, protected):
    return {'checkpoint':str(path.relative_to(W)), 'sha256':hashlib.sha256(path.read_bytes()).hexdigest(),
            'qualified_on_protected_48':protected,'purpose':'Research tests only; not an application deployment'}
check=next(r for r in report['snapshots_checked'] if r['step']==12)
registry['latest_trained']=record(R/'snapshot-12.pt',check['accepted'])
accepted=bool(report['selected_step']) and correct>=38
if accepted: registry['accepted']=record(R/'candidate.pt',True)
registry['default_for_subsequent_research_tests']='accepted'
registry['qualification']={'protected_48':bool(report['selected_step']), 'logic_reference_reading_correct':correct,
 'logic_reference_reading_total':69,'improves_or_preserves_previous_gate_score':correct>=38,
 'accepted_for_research':accepted,'application_replacement_qualified':bool(report['selected_step']) and correct==69,
 'application_deployed':False,'written_rule_hints_in_training':True,'written_rule_hints_in_final_test':False,
 'verified_table_in_final_test':True}
(W/'MODEL_FOR_NEXT_TESTS.json').write_text(json.dumps(registry,ensure_ascii=False,indent=2),encoding='utf-8')
(R/'qualification.json').write_text(json.dumps(registry['qualification'],ensure_ascii=False,indent=2),encoding='utf-8')
print(json.dumps(registry,ensure_ascii=False))
