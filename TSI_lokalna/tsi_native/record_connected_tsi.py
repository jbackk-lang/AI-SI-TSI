from pathlib import Path
import json,hashlib
W=Path(__file__).resolve().parent;R=Path((str(__import__('pathlib').Path(__file__).resolve().parents[1] / 'tsi_general/integrated_math')));p=R/'manifest.json';manifest=json.loads(p.read_text(encoding='utf-8'));items={i['path']:i for i in manifest['manifest']}
for name in ('backend.py','worker.py','client.py','code/manager/native_reader.py','code/tsi_core/manager_math.py','tsi_modules.json'):
 f=R/name;items[name]=dict(path=name,bytes=f.stat().st_size,sha256=hashlib.sha256(f.read_bytes()).hexdigest())
manifest.update(manifest=list(items.values()),files=len(items),bytes=sum(i['bytes'] for i in items.values()),runtime='persistent_reader_and_math_worker',mathematics_and_budget=True)
p.write_text(json.dumps(manifest,ensure_ascii=False,indent=2),encoding='utf-8')
record=dict(date='2026-10-23',shared_service=str(R),applications=['TSI-math-validator-5','TSI-MUZ'],mathematics_and_reader_same_worker=True,mathematics_tests=json.loads((W/'persistent-math-performance.json').read_text(encoding='utf-8')),budget_tests=json.loads((W/'muz-shared-budget-compatibility.json').read_text(encoding='utf-8')),http_tests=json.loads((W/'application-gateway-http-report.json').read_text(encoding='utf-8')),new_free_language_weights_deployed=False,language_training='relational-binding-20261023-v2',remaining=['Complete broader language training with retained memory','Cold model initialization still takes tens of seconds','Portable packages and public README have not been refreshed in this integration'])
(W/'TSI_CONNECTED_STATE_20261023.json').write_text(json.dumps(record,ensure_ascii=False,indent=2),encoding='utf-8')
print(json.dumps(dict(math_tests=7,budget_tests=5,applications=2,new_free_language_weights_deployed=False)))
