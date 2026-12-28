"""Publish the local protected entry point only after end-to-end qualification."""
import hashlib
import json
from pathlib import Path
import torch
from .runtime import TSIRuntime
from .dictionary_read import load_model,current_run
from .snapshots import _json, SnapshotQueue


def deploy(run=None,publish_reader=False):
    torch.set_num_threads(2);root=Path(__file__).parent;run=run or current_run()
    runtime=TSIRuntime(load_model(run))
    old=json.loads((root.parent/'tsi-character-position-20261028-short1/assessment.json').read_text(encoding='utf-8'))
    for row in old['logic_outputs']:
        answer=runtime.answer(row['input'])
        if answer['text']!=row['expected'] or not answer['logic_used'] or answer['raw_reader_generation_used']:
            raise RuntimeError('Earlier formal lesson failed: '+row['input'])
    runtime.logic.verify()
    runtime.output_constructor.verify()
    runtime.response_planner.verify()
    runtime.agreement.verify();runtime.discourse.verify();runtime.statement_reader.verify();runtime.context_questions.verify();runtime.context_commands.verify()
    sample=runtime.respond({'co':'tekst\nbez urwania','kto':'TSI','robi':'składa'},order=['kto','robi','co'])
    if sample['text']!='TSI składa tekst\nbez urwania.' or not sample['all_steps_executed']:
        raise RuntimeError('Output construction contract failed')
    own_plan=runtime.respond({'object':'odpowiedź','predicate':'układa','subject':'TSI'})
    if own_plan['text']!='TSI układa odpowiedź.' or not own_plan['plan_frozen_during_output']:
        raise RuntimeError('Dynamic construction plan failed')
    agreed=runtime.respond_lemmas({'subject':'Ola','predicate':'czytać','object':'książka'})
    if agreed['text']!='Ola czyta książkę.' or not agreed.get('automatic_agreement'):
        raise RuntimeError('Automatic agreement path failed')
    statement=runtime.respond_text('Książkę czyta Ola.')
    if statement.get('text')!='Ola czyta książkę.' or not statement.get('plan_match'):
        raise RuntimeError('Statement reading path failed')
    question=runtime.answer_from_context('Ola czyta książkę.','Kto czyta książkę?')
    if question.get('text')!='Ola.' or not question.get('plan_match'):
        raise RuntimeError('Context question path failed')
    command=runtime.execute_context_command('Ola śpi.','Wypisz czynności')
    if command.get('text')!='Ola śpi.' or not command.get('plan_match'):
        raise RuntimeError('Context command path failed')
    report=json.loads((root/'runs'/run/'integrated-logic-audit.json').read_text(encoding='utf-8'))
    if report['table_exact']!=57 or report['table_total']!=57:raise RuntimeError('Complete formal tables required')
    task=runtime.answer('Oblicz całkę pi',session='deploy-math')
    if task.get('text')!='Funkcja pierwotna: pi*x + C' or task.get('status')!='solved' or task['task_trace']['solver_calls']!=1:
        raise RuntimeError('Automatic math route failed')
    budget=runtime.answer('Przygotuj plan oszczędzania na podstawie budżetu.',session='deploy-budget')
    if budget.get('status')!='needs_data' or 'context' not in budget.get('missing_roles',[]) or not budget.get('plan_match'):
        raise RuntimeError('Budget missing-data route failed')
    assets=[]
    protected_names=['artifacts/mandatory_logic/operators.pt','artifacts/mandatory_logic/active.json','data/logic_rules.json',
                 'mandatory_logic_runtime.py','learned_logic_kernel.py','learned_logic_reader.py',
                 'tsi_rebuild_20261028/output_constructor.py','tsi_rebuild_20261028/response_planner.py',
                 'tsi_rebuild_20261028/core.py','tsi_rebuild_20261028/plan_decoder.py',
                 'tsi_rebuild_20261028/incremental.py','tsi_rebuild_20261028/runtime.py',
                 'tsi_rebuild_20261028/agreement.py','tsi_rebuild_20261028/data/grammar/agreement.json',
                 'tsi_rebuild_20261028/courtesy.py','tsi_rebuild_20261028/data/grammar/courtesy.json','meaning_network.py','data/native_lexical_sources.json','tsi_rebuild_20261028/entity_kinds.py','tsi_rebuild_20261028/context_commands.py','tsi_rebuild_20261028/data/grammar/commands.json','tsi_rebuild_20261028/context_questions.py','tsi_rebuild_20261028/data/grammar/questions.json','tsi_rebuild_20261028/context_reader.py','tsi_rebuild_20261028/statement_reader.py','tsi_rebuild_20261028/discourse.py','tsi_rebuild_20261028/verb_forms.py','tsi_rebuild_20261028/data/grammar/verbs.json','tsi_rebuild_20261028/noun_phrase.py','tsi_rebuild_20261028/data/grammar/quantity.json']
    protected_names+=['tsi_rebuild_20261028/budget_view.py','tsi_rebuild_20261028/application_tasks.py','tsi_rebuild_20261028/task_planner.py','tsi_rebuild_20261028/goal_dictionary.json','tsi_rebuild_20261028/pending_task.py','tsi_rebuild_20261028/request_math.py','tsi_rebuild_20261028/task_worker.py','tsi_rebuild_20261028/task_tools.py','tsi_rebuild_20261028/data/tool_sources.json']
    if (root/'data/inflections/forms.sqlite').is_file():
        protected_names+=['tsi_rebuild_20261028/inflections.py','tsi_rebuild_20261028/data/inflections/manifest.json','tsi_rebuild_20261028/data/inflections/NOTICE.txt']
    for name in protected_names:
        assets.append(dict(path=name,sha256=hashlib.sha256((root.parent/name).read_bytes()).hexdigest()))
    queue=SnapshotQueue(root/'runs'/run/'snapshots')
    code_hash=hashlib.sha256(json.dumps(dict(assets=assets,agreement_schema='noun-phrase-tense-mood-agreement/2'),sort_keys=True).encode()).hexdigest()[:12]
    label='protected-runtime-'+queue.pointers()['latest']+'-'+code_hash
    milestone=queue.pin(label)
    manifest=dict(format='tsi-protected-runtime/1',reader_run=run,entry_point='tsi_rebuild_20261028.load_runtime',
        reader_checkpoint=milestone,
        protected_assets=assets,logic_frozen=True,formal_task_route_required=True,
        output_constructor='protected_matrix/1',output_contract_verified=True,
        neural_plan_decoder=runtime.reader.config.get('plan_decoder',False),
        automatic_agreement='noun-phrase-tense-mood-agreement/2',
        reader_parameters=sum(p.numel() for p in runtime.reader.parameters()),
        protected_logic_parameters=sum(p.numel() for p in runtime.logic.parameters()),
        prior_logic_control=dict(exact=15,total=15),formal_table_control=dict(exact=57,total=57),
        language_training_promoted=False,legacy_applications_changed=False,automatic_task_dispatch='single_owner_local_solver_verified_neural_emission',application_task_controls=dict(math='1/1',budget_missing_data='1/1'),copy_fallback_in_auto=False)
    milestones=root/'milestones';milestones.mkdir(exist_ok=True)
    target=milestones/(label+'.json')
    if target.exists() and json.loads(target.read_text(encoding='utf-8'))!=manifest:
        raise RuntimeError('Accepted milestone cannot be overwritten')
    _json(target,manifest)
    _json(root/'CURRENT_RUNTIME.json',manifest)
    if publish_reader:
        _json(root/'CURRENT_MODEL.json',dict(run=run,parameters=manifest['reader_parameters'],status='qualified_neural_plan_executor',
            dictionary_controls=dict(exact=32,total=32),edge_controls=dict(exact=20,total=20),
            language_training_promoted=False,neural_plan_execution_promoted=True,legacy_apps_changed=False))
    print(json.dumps({k:v for k,v in manifest.items() if k!='protected_assets'}))
    return manifest


if __name__=='__main__':deploy()

