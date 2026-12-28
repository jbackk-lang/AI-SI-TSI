"""Record inspection of actual replies, qualification, and explicit research provenance."""
from pathlib import Path
import copy,hashlib,json
W=Path(__file__).resolve().parent
expected=['Tożesz porozarozeletowy.','Tak2.','Spotkanie jest o 16.','Spodobieństwo 16.',
          'Spotkych odmian rozumowania to 17.','Spotkanie jest o 11.']
reasons=['Niepoprawne słowa zamiast powitania.','Niepoprawne zdanie z przypadkową cyfrą.',
         'Niepowiązana i niepodana godzina zamiast rozmowy o książkach.',
         'Uszkodzone słowo i niepowiązana liczba zamiast rady do opowieści.',
         'Uszkodzone zdanie i 17 zamiast odczytanej zmiany 7 → 11.',
         'Poprawna aktualna godzina 11 po kontrolowanym ponownym generowaniu.']
for name in ['unified-conversation-20261024-v3','unified-conversation-20261024-v3-rehearsal']:
    R=W/name;evaluation=json.loads((R/'evaluation.json').read_text(encoding='utf-8'))
    assert [r['answer'] for r in evaluation['rows']]==expected,'Replies changed; inspect before assigning a review'
    temporal=evaluation['rows'][-1]['response']['unified_conversation']['generation']
    assert temporal['timdr_revision']['selected']==1
    review=dict(rehearsal_adequate=0,rehearsal_total=2,fresh_adequate=1,fresh_total=4,
        successful_time_answer_uses_matrix_constrained_revision=True,qualified=False,
        evaluation_type='manual review of literal answers; not token matching to one wording',
        rows=[dict(user=r['user'],answer=r['answer'],adequate=i==5,reason=reasons[i]) for i,r in enumerate(evaluation['rows'])])
    (R/'evaluation-review.json').write_text(json.dumps(review,ensure_ascii=False,indent=2),encoding='utf-8')
R=W/'unified-conversation-20261024-v3-rehearsal'
result=json.loads((R/'generator-result.json').read_text(encoding='utf-8'))
assert result['protected_exact']==result['protected_total']==48
decision=dict(retention_before=46,retention_after=48,rehearsal_updates=3,
    general_conversation_improved=False,accepted_for_application=False,default_deployed=False,
    reason='Recovered all 48 old answers; free conversation remains 0/2 rehearsed and 1/4 fresh, same as before rehearsal.',
    next_training_focus='Basic full-sentence generation and short conversations; keep full protected-set rehearsal and actual-reader inputs.')
(R/'qualification.json').write_text(json.dumps(decision,indent=2),encoding='utf-8')
registry_path=W/'MODEL_FOR_NEXT_TESTS.json'
registry=json.loads(registry_path.read_text(encoding='utf-8'));accepted=copy.deepcopy(registry['accepted'])
backup=R/'model-registry-before.json'
if not backup.exists():backup.write_text(json.dumps(registry,ensure_ascii=False,indent=2),encoding='utf-8')
new=dict(checkpoint=str((R/result['checkpoint']).relative_to(W)),sha256=result['sha256'],
    qualified_on_protected_48=True,application_replacement_qualified=False,application_deployed=False,
    purpose='Explicit latest research candidate after reader-matched training and full protected rehearsal',
    validation=dict(original_48_correct=48,original_48_total=48,dialogue_rehearsal_correct=0,
        dialogue_rehearsal_total=2,dialogue_fresh_correct=1,dialogue_fresh_total=4,
        fresh_time_answer_matrix_constrained=True),
    previous_untested_benchmarks_not_carried_forward=True)
assert hashlib.sha256((W/new['checkpoint']).read_bytes()).hexdigest()==new['sha256']
registry['latest_trained']=new
registry['last_training_qualification']={**decision,'accepted_sha256':accepted['sha256'],'latest_trained_sha256':new['sha256']}
assert registry['accepted']==accepted and registry['default_for_subsequent_research_tests']=='accepted'
registry_path.write_text(json.dumps(registry,ensure_ascii=False,indent=2),encoding='utf-8')
print(json.dumps(dict(retention='48/48',dialogue='0/2 rehearsed; 1/4 fresh',latest_research_record_updated=True,accepted_and_default_unchanged=True)))
