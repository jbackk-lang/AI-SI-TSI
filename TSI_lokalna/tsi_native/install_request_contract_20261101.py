import ast,shutil
from pathlib import Path
ROOT=Path(__file__).parent;APP=Path((str(__import__('pathlib').Path(__file__).resolve().parents[1] / 'tsi_general')))
backup=APP/'backups/before-request-contract-20261101';backup.mkdir(parents=True,exist_ok=True)
for name in ('assistant.py','tsi_shared/planner.py','tsi_shared/tasks.py'):
    target=backup/name;target.parent.mkdir(parents=True,exist_ok=True)
    if not target.exists():shutil.copy2(APP/name,target)
shutil.copy2(ROOT/'request_contract_20261101.py',APP/'request_contract.py')
path=APP/'assistant.py';text=path.read_text(encoding='utf-8')
if 'contract_result=' not in text:
    text=text.replace("  native_source_result=native_source_command(self,text,data,session) if mode=='auto' else None", "  from request_contract import route as request_contract_route\n  contract_result=request_contract_route(self,text,data,session) if mode=='auto' else None\n  native_source_result=contract_result if contract_result is not None else native_source_command(self,text,data,session) if mode=='auto' else None",1)
if 'decision_frame=contract_result' not in text:
    text=text.replace("  contract_result=request_contract_route(self,text,data,session) if mode=='auto' else None", "  contract_result=request_contract_route(self,text,data,session) if mode=='auto' else None\n  if contract_result and contract_result.get('request_decision'):data['_understanding'].update(goal=contract_result['request_decision']['act']+':'+contract_result['request_decision']['topic'],decision_frame=contract_result['request_decision'])",1)
text=text.replace('2026-11-01-source-relations-3','2026-11-01-request-contract-1')
ast.parse(text);path.write_text(text,encoding='utf-8')
path=APP/'tsi_shared/planner.py';text=path.read_text(encoding='utf-8')
if 'matrix_product_is_not_inverse_verification' not in text:
    text=text.replace("  if active & {'conditional','explain','forbidden'}:", "  if 'verify_inverse' in active and 'inverse' not in active:\n   return {'status':'not_applicable','reason':'matrix_product_is_not_inverse_verification','reading':trace}\n  if active & {'conditional','explain','forbidden'}:",1)
ast.parse(text);path.write_text(text,encoding='utf-8')
path=APP/'tsi_shared/tasks.py';text=path.read_text(encoding='utf-8')
if "planned['status']=='not_applicable'" not in text:
    text=text.replace("  if planned['status']=='needs_data':", "  if planned['status']=='not_applicable':return None\n  if planned['status']=='needs_data':",1)
ast.parse(text);path.write_text(text,encoding='utf-8')
print('Act/object/argument decision contract installed; matrix inverse precondition corrected.')
