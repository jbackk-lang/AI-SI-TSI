"""Compare application logic dispatch with the direct-generator research path."""
from pathlib import Path
import json,sys,hashlib,importlib.util,types
W=Path(__file__).resolve().parent;R=W/'pre-logic-rollback-audit-20261024-v1'
app_root=Path((str(__import__('pathlib').Path(__file__).resolve().parents[1] / 'tsi_general')))
sys.path.insert(0,str(app_root))
spec=importlib.util.spec_from_file_location('diagnostic_app_logic_service',app_root/'learned_logic_service.py')
service=importlib.util.module_from_spec(spec);spec.loader.exec_module(service)
app=types.SimpleNamespace(root=app_root)
row=next(r for r in json.loads((W/'consolidation-20261024-v1/logic-8.json').read_text(encoding='utf-8')) if r['gate']=='AND' and r['operands']==['F','U'])
tests=[]
for text in ('F AND U','logika: F AND U',row['prompt']):
    result=service.route(app,'auto',text,dict(response_language='pl'))
    tests.append(dict(text=text,handled=result is not None,
        result=result.get('result') if result else None,
        model=result.get('learned_logic',{}).get('model') if result else None))
assert tests[0]['result']=='F' and tests[1]['result']=='F' and not tests[2]['handled']
result=dict(date='2026-10-24',application_service_tests=tests,
    current_research_encoder_format='tsi_rehearsed_joint_v1',
    current_research_encoder_has_logic_operator_weights=False,
    research_runtime_calls='cores[0].represent + cores[1].represent + cross-attention decoder',
    research_runtime_calls_application_router=False,
    application_logic_route_registered='assistant.route calls learned_logic_service.route',
    app_service_sha256=hashlib.sha256((app_root/'learned_logic_service.py').read_bytes()).hexdigest(),
    root_cause='The direct-generator research path loads a base encoder checkpoint without the separate learned logic module and bypasses application dispatch. The application logic dispatch handles explicit formal expressions; the prose benchmark prompt is not dispatched there.',
    scope='Actual installed service called in isolation, without opening or writing user conversation storage. This is not an HTTP end-to-end test of a running server.')
(R/'connection-diagnosis.json').write_text(json.dumps(result,ensure_ascii=False,indent=2),encoding='utf-8')
print(json.dumps(result,ensure_ascii=False))
