"""Qualify saved context candidates using actual held-out dialogue traces."""
import copy,hashlib,json
from pathlib import Path
W=Path(__file__).resolve().parent;DATA=W/'language-foundation-20261024-v1'
variants=[]
for name,label in [('context-1','Added decoder layers'),('context-full-1','Entire decoder'),('joint-context-1','Both encoders and entire decoder')]:
    R=DATA/name;record=json.loads((R/'generator-result.json').read_text(encoding='utf-8'))
    held=json.loads((R/'held-summary.json').read_text(encoding='utf-8'))
    assert hashlib.sha256((R/record['checkpoint']).read_bytes()).hexdigest()==record['sha256']
    assert record['protected_exact']==48 and record['core_exact']==8
    variants.append(dict(name=name,training=label,parent_sha256=record['parent_sha256'],
        selected_steps=record['steps'],teaching_correct=record['focus_exact'],teaching_total=56,
        retained_correct=56,retained_total=56,held_before=held['before']['dialogue_exact'],
        held_after=held['after']['dialogue_exact'],held_total=8,first_turn_correct=held['after']['first_exact'],
        checkpoint_sha256=record['sha256']))
assert len({r['parent_sha256'] for r in variants})==1
R=DATA/'joint-context-1';record=json.loads((R/'generator-result.json').read_text(encoding='utf-8'))
proof=json.loads((R/'protected56.json').read_text(encoding='utf-8'));assert proof['total']==56 and all(r['causal_greedy_exact'] for r in proof['proof'])
updates=json.loads((R/'weight-update-step-10.json').read_text(encoding='utf-8'))
assert updates['frozen_rules_unchanged'] and updates['encoder_0']['changed_tensors']>0 and updates['encoder_1']['changed_tensors']>0
held=json.loads((R/'held-dialogues.json').read_text(encoding='utf-8'))['rows'];after=[r for r in held if r['model']=='after']
assert sum(r['exact'] for r in after)==1 and after[1]['answer']=='Proszę bardzo.'
comparison=dict(variants=variants,selected_for_further_joint_training='joint-context-1',
    default_application_deployed=False,application_replacement_qualified=False,
    selection_reason='First held-out complete dialogue success with confirmed updates to both encoder memories; all 56 protected answers retained',
    limitation='Different trainable policies and update counts; this is a development comparison on eight small held-out combinations, not a broad language benchmark',
    held_out_used_for_optimization=False,held_out_used_for_checkpoint_selection=False,
    next_requirement='Improve two-turn context generalization while retaining all 56 protected answers')
(DATA/'context-comparison.json').write_text(json.dumps(comparison,indent=2),encoding='utf-8')
registry_path=W/'MODEL_FOR_NEXT_TESTS.json';registry=json.loads(registry_path.read_text(encoding='utf-8'));accepted=copy.deepcopy(registry['accepted'])
archive=R/'model-registry-before.json'
if not archive.exists():archive.write_text(json.dumps(registry,ensure_ascii=False,indent=2),encoding='utf-8')
registry['latest_trained']=dict(checkpoint=str((R/record['checkpoint']).relative_to(W)),sha256=record['sha256'],
    purpose='Joint encoder and decoder continuation on two-turn dialogue contexts',
    qualified_on_protected_48=True,qualified_on_extended_56=True,
    application_replacement_qualified=False,application_deployed=False,parameters=23542811,
    validation=dict(old_48_correct=48,old_48_total=48,new_core_correct=8,new_core_total=8,
        teaching_dialogues_correct=8,teaching_dialogues_total=56,new_dialogues_correct=1,new_dialogues_total=8),
    protected_examples=str((R/'protected56.json').relative_to(W)),
    source_encoders_trained=True,decoder_trained=True,explicit_rule_matrices_frozen=True,
    previous_untested_benchmarks_not_carried_forward=True)
registry['last_training_qualification']=dict(accepted_for_application=False,application_deployed=False,
    accepted_sha256=accepted['sha256'],candidate_sha256=record['sha256'],
    reason='Protected 56/56 retained; held-out dialogue accuracy 1/8 is below the required language level')
assert registry['accepted']==accepted and registry['default_for_subsequent_research_tests']=='accepted'
registry_path.write_text(json.dumps(registry,ensure_ascii=False,indent=2),encoding='utf-8')
print(json.dumps(dict(protected='56/56',joint_training='8/56',held_before='0/8',held_after='1/8',source_encoders_updated=True,default_changed=False)))
