from pathlib import Path
import json,hashlib
W=Path(__file__).resolve().parent;R=W/'balanced-time-consolidation-20261023-v1'
report=json.loads((R/'report.json').read_text(encoding='utf-8'))
rows=json.loads((R/'after-logic.json').read_text(encoding='utf-8'))
registry=json.loads((W/'MODEL_FOR_NEXT_TESTS.json').read_text(encoding='utf-8'))
correct=sum(r['correct'] for r in rows)
selected=next((r for r in report['snapshots_checked'] if r['step']==report['selected_step']),None)
latest=next(r for r in report['snapshots_checked'] if r['step']==10)
def record(path,check):
    return {'checkpoint':str(path.relative_to(W)),'sha256':hashlib.sha256(path.read_bytes()).hexdigest(),
            'qualified_on_protected_48':check['correct']==48,'purpose':'Research tests only; not an application deployment',
            'validation':{'protected_correct':check['correct'],'protected_total':48,
                          'previous_logic_retained':check['preserved_logic_correct'],'previous_logic_total':46}}
registry['latest_trained']=record(R/'snapshot-10.pt',latest)
accepted=selected is not None and selected['correct']==48 and selected['preserved_logic_correct']==46 and correct>=46
qualification={'selected_step':report['selected_step'],'accepted_for_research':accepted,
 'protected_48_correct':selected['correct'] if selected else None,'prior_logic_46_retained':selected['preserved_logic_correct'] if selected else None,
 'reference_logic_correct':correct,'reference_logic_total':69,
 'time_transfer_correct':report['time_transfer_correct'],'time_transfer_total':report['time_transfer_total'],
 'application_replacement_qualified':accepted and correct==69 and report['time_transfer_correct']==report['time_transfer_total'],
 'application_deployed':False,'written_hint_in_logic_test':False,'verified_reference_in_logic_test':True,
 'written_hint_in_time_test':False,'time_test_uses_new_number_pairs_and_reworded_stories':True}
registry['last_training_qualification']=qualification
if accepted:
    registry['accepted']=record(R/'candidate.pt',selected)
    registry['accepted']['validation'].update(reference_logic_correct=correct,reference_logic_total=69,
        source_id=2,time_transfer_correct=report['time_transfer_correct'],time_transfer_total=report['time_transfer_total'])
    registry['qualification']=qualification;registry['selected_step']=report['selected_step']
registry['default_for_subsequent_research_tests']='accepted'
temp=W/'MODEL_FOR_NEXT_TESTS.json.tmp';temp.write_text(json.dumps(registry,ensure_ascii=False,indent=2),encoding='utf-8');temp.replace(W/'MODEL_FOR_NEXT_TESTS.json')
(R/'qualification.json').write_text(json.dumps(qualification,ensure_ascii=False,indent=2),encoding='utf-8')
print(json.dumps(qualification,ensure_ascii=False))
