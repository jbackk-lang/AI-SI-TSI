from pathlib import Path
import json,hashlib
W=Path(__file__).resolve().parent;R=W/'native-capacity-20261023-v1'
report=json.loads((R/'expansion-report.json').read_text(encoding='utf-8'))
path=R/'seed.pt';sha=hashlib.sha256(path.read_bytes()).hexdigest()
assert sha==report['checkpoint_sha256']
assert report['protected_correct']==report['protected_total']==98
assert report['max_logit_difference']==0 and report['old_weights_unchanged'] and report['frozen_rules_unchanged']
registry=json.loads((W/'MODEL_FOR_NEXT_TESTS.json').read_text(encoding='utf-8'))
assert registry['accepted']['sha256']==report['parent_sha256']
backup=W/'MODEL_BEFORE_CAPACITY_20261023.json'
assert not backup.exists();backup.write_text(json.dumps(registry,ensure_ascii=False,indent=2),encoding='utf-8')
validation=dict(protected_correct=48,protected_total=48,protected_all_correct=98,protected_all_total=98,
    reference_logic_correct=47,reference_logic_total=69,time_transfer_correct=3,time_transfer_total=16,
    fresh_time_correct=0,fresh_time_total=16,unchanged_function_verified=True)
registry['accepted']=dict(checkpoint=str(path.relative_to(W)),sha256=sha,qualified_on_protected_48=True,
    purpose='Research model expanded with function-preserving layers; not an application deployment',
    validation=validation,parameters=report['new_parameters'],decoder_layers=12)
registry['qualification']=dict(accepted_for_research=True,capacity_expansion_only=True,
    performance_improvement_claimed=False,protected_98_correct=98,old_weights_unchanged=True,
    application_replacement_qualified=False,application_deployed=False)
registry['selected_step']=0;registry['default_for_subsequent_research_tests']='accepted'
temp=W/'MODEL_FOR_NEXT_TESTS.json.tmp';temp.write_text(json.dumps(registry,ensure_ascii=False,indent=2),encoding='utf-8');temp.replace(W/'MODEL_FOR_NEXT_TESTS.json')
(R/'qualification.json').write_text(json.dumps(registry['qualification'],ensure_ascii=False,indent=2),encoding='utf-8')
print(json.dumps(dict(accepted_sha256=sha,parameters=report['new_parameters'],protected=98,performance_unchanged=True,deployed=False)))
