"""Record literal-output review and preserve the accepted/default registry."""
import copy,hashlib,json
from pathlib import Path
W=Path(__file__).resolve().parent;R=W/'language-foundation-20261024-v1/run-2'
load=lambda name:json.loads((R/name).read_text(encoding='utf-8'))
record=load('generator-result.json');evaluation=load('evaluation.json');weights=load('weight-check.json')
core=[r for r in evaluation['rows'] if r['split']=='rehearsal']
assert len(core)==8 and all(r['exact'] for r in core)
assert all('constrained_decoding' not in r['response']['unified_conversation']['generation'] for r in core)
held=[r for r in evaluation['rows'] if r['split']=='held_out' and r['stage']==0]
assert [r['actual'] for r in held]==['W le to uporządkowany?','W lesie rosną drzewa.',
    'Deszcz stukał o parapet. Ulica powoli pustoszała.','Dzień dobry! Oli?']
assert all(weights.values())
history=load('training-history.json')['feedback']
selected=next(r for r in history if r['step']==record['steps'])
record.update(selected_stage=selected['stage'],selected_replay_updates=selected['replay_updates'],
    attempted_highest_stage=record['highest_stage_reached'])
(R/'generator-result.json').write_text(json.dumps(record,indent=2),encoding='utf-8')
review=dict(core_correct=8,core_total=8,core_all_native_unconstrained=True,
    new_simple_semantic_correct=2,new_simple_total=4,new_simple_exact=1,
    new_simple_verdicts=[False,True,True,False],
    semantic_criterion='Literal reply must answer the actual request in grammatical complete sentences; different valid wording is allowed',
    grammar_semantic_correct=0,grammar_total=18,selected_stage=0,grammar_not_trained_in_selected_checkpoint=True,
    application_replacement_qualified=False,default_deployed=False,
    scope='Eight known single-turn exercises, four new simple instructions, eighteen later-stage grammar cases')
dialogue=load('evaluation-dialogue.json')['rows']
assert dialogue[0]['answer']==core[0]['actual']
assert dialogue[1]['answer']!=core[2]['actual']
assert dialogue[1]['response']['unified_conversation']['context_budget']['retained_turns']==1
assert dialogue[-1]['response']['unified_conversation']['generation']['timdr_revision']['selected']==1
review['same_dialogue_probe']=dict(rehearsal_correct=1,rehearsal_total=2,fresh_correct=1,fresh_total=4,
    current_time_requires_constrained_revision=True,known_chat_fails_after_greeting=True,
    model_trained_between_turns=False,history_silently_dropped=False)
(R/'evaluation-review.json').write_text(json.dumps(review,ensure_ascii=False,indent=2),encoding='utf-8')
registry_path=W/'MODEL_FOR_NEXT_TESTS.json';registry=json.loads(registry_path.read_text(encoding='utf-8'))
accepted=copy.deepcopy(registry['accepted']);backup=R/'model-registry-before.json'
if not backup.exists():backup.write_text(json.dumps(registry,ensure_ascii=False,indent=2),encoding='utf-8')
actual_hash=hashlib.sha256((R/record['checkpoint']).read_bytes()).hexdigest();assert actual_hash==record['sha256']
registry['latest_trained']=dict(checkpoint=str((R/record['checkpoint']).relative_to(W)),sha256=actual_hash,
    purpose='Native full-sentence teaching candidate with untied output matrix',
    qualified_on_protected_48=True,qualified_on_extended_56=True,application_replacement_qualified=False,
    application_deployed=False,parameters=record['initial_identity']['new_parameters'],
    validation=dict(old_48_correct=48,old_48_total=48,new_core_correct=8,new_core_total=8,
        new_simple_semantic_correct=2,new_simple_total=4,new_grammar_correct=0,new_grammar_total=18,
        conversation_rehearsal_correct=1,conversation_rehearsal_total=2,conversation_fresh_correct=1,conversation_fresh_total=4),
    protected_examples=str((R/'protected56.json').relative_to(W)),
    previous_untested_benchmarks_not_carried_forward=True)
registry['last_training_qualification']=dict(accepted_for_application=False,application_deployed=False,
    accepted_sha256=accepted['sha256'],candidate_sha256=actual_hash,
    reason='Mastered known single-turn exercises and retained 48 old replies; novel roles and multi-turn dialogue remain incomplete')
assert registry['accepted']==accepted and registry['default_for_subsequent_research_tests']=='accepted'
registry_path.write_text(json.dumps(registry,ensure_ascii=False,indent=2),encoding='utf-8')
print(json.dumps(dict(core='8/8',protected='56/56',new_simple='2/4',new_grammar='0/18',default_changed=False)))
