from pathlib import Path
import json
from relation_student import MODELS_LIST,ROLES,WIDTH
stage=Path(__file__).parent;r=json.loads((stage/'student_run/report.json').read_text(encoding='utf-8'))
(stage/'student_run/evaluation_manifest.json').write_text(json.dumps({'checkpoint':'candidate.pt','sha256':r['checkpoint_sha256'],'threshold':r['threshold'],'model_ids':MODELS_LIST,'role_ids':ROLES,'feature_width':WIDTH}),encoding='utf-8')
from relation_student import run_student
cases=json.loads((stage/'student_challenge.json').read_text(encoding='utf-8'));records=[]
for case in cases:
    result=run_student({'rows':case['rows']},_manifest=stage/'student_run/evaluation_manifest.json')
    prediction=result.get('prediction',{})
    if case.get('clarify'):passed=result['status'] in ('invalid_input','needs_input')
    elif case['model']=='unsupported':passed=result['status']=='needs_input' and prediction.get('model')=='unsupported'
    else:passed=result['status']=='solved' and result['model']==case['model'] and prediction['roles']==case['roles']
    records.append({'id':case['id'],'passed':passed,'result':result})
report={'n':len(records),'passed':sum(row['passed'] for row in records),'rows':records,'scope':'Seven exploratory scenarios fixed before final evaluation; no retraining or model selection based on them.'}
(stage/'student_run/challenge.json').write_text(json.dumps(report,ensure_ascii=False,indent=2),encoding='utf-8')
print(json.dumps({'n':report['n'],'passed':report['passed'],'failed':[row['id'] for row in records if not row['passed']]},ensure_ascii=False),flush=True)
