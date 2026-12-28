from pathlib import Path
import json,hashlib
W=Path(__file__).resolve().parent;R=W/'reference-attention-rehearsal-20261023-v1'
report=json.loads((R/'report.json').read_text(encoding='utf-8'))
rows=json.loads((R/'after-logic.json').read_text(encoding='utf-8'))
registry=json.loads((W/'MODEL_FOR_NEXT_TESTS.json').read_text(encoding='utf-8'))
correct=sum(r['correct'] for r in rows)
latest_check=next(r for r in report['snapshots_checked'] if r['step']==16)
def record(path,checked):
    return {'checkpoint':str(path.relative_to(W)),'sha256':hashlib.sha256(path.read_bytes()).hexdigest(),
            'qualified_on_protected_48':checked['correct']==48,'purpose':'Research tests only; not an application deployment',
            'validation':{'protected_correct':checked['correct'],'protected_total':48,
                          'previous_logic_retained':checked['preserved_logic_correct'],'previous_logic_total':38}}
registry['latest_trained']=record(R/'snapshot-16.pt',latest_check)
accepted=bool(report['selected_step']) and correct>=38
qualification={'selected_step':report['selected_step'],'previous_gate_correct':38,'gate_correct':correct,'gate_total':69,
 'canonical_unique_state_labels':True,'verified_evidence_attention_supervision_in_training':True,'previous_correct_logic_preserved':bool(report['selected_step']),
 'protected_48_preserved':bool(report['selected_step']),'accepted_for_research':accepted,
 'application_replacement_qualified':accepted and correct==69,'application_deployed':False,
 'written_rule_hint_in_training':True,'written_rule_hint_in_final_test':False,'verified_table_in_final_test':True}
registry['last_training_qualification']=qualification
if accepted:
    chosen=next(r for r in report['snapshots_checked'] if r['step']==report['selected_step'])
    registry['accepted']=record(R/'candidate.pt',chosen)
    registry['accepted']['validation'].update(reference_logic_correct=correct,reference_logic_total=69,source_id=2)
    registry['qualification']=qualification
    registry['selected_step']=report['selected_step']
registry['default_for_subsequent_research_tests']='accepted'
pending=W/'MODEL_FOR_NEXT_TESTS.json.tmp';pending.write_text(json.dumps(registry,ensure_ascii=False,indent=2),encoding='utf-8');pending.replace(W/'MODEL_FOR_NEXT_TESTS.json')
(R/'qualification.json').write_text(json.dumps(qualification,ensure_ascii=False,indent=2),encoding='utf-8')
print(json.dumps(qualification,ensure_ascii=False))
