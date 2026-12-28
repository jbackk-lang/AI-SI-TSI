"""Final end-to-end audit; predictions never receive gold labels."""
import json
from pathlib import Path
import torch
import sympy as s
from relation_student import RelationStudent,constrained_predict
from relations import solve_relation

stage=Path(__file__).parent;run=stage/'student_run'
report=json.loads((run/'report.json').read_text(encoding='utf-8'))
protocol=json.loads((run/'protocol.json').read_text(encoding='utf-8'))
model=RelationStudent();model.load_state_dict(torch.load(run/'candidate.pt',weights_only=True)['weights']);torch.set_num_threads(1)
rows=protocol['splits']['final'];predictions=constrained_predict(model,[{'rows':row['rows']} for row in rows]);cache={};records=[]
def execute(family,roles,table,quantity_kind):
    missing=[index for index,row in enumerate(table) if row['value']=='']
    if len(missing)!=1:return {'status':'invalid_input'}
    index=missing[0];payload={'model':family,'target':roles[index],'givens':{role:{'value':row['value'],'unit':row['unit']} for i,(role,row) in enumerate(zip(roles,table)) if i!=index},'output_unit':table[index]['unit'],'quantity_kind':quantity_kind}
    key=json.dumps(payload,sort_keys=True)
    if key not in cache:
        try:cache[key]=solve_relation(payload)
        except (ValueError,KeyError):cache[key]={'status':'invalid_input'}
    return cache[key]

for gold,prediction in zip(rows,predictions):
    confidence=prediction['confidence']
    accepted=confidence>=.9 and prediction['model']!='unsupported'
    record={'expected_model':gold['model'],'predicted_model':prediction['model'],'accepted':accepted,'correct':False}
    if accepted:
        result=execute(prediction['model'],prediction['roles'],gold['rows'],gold.get('quantity_kind','mass'))
        expected=execute(gold['model'],gold['roles'],gold['rows'],gold.get('quantity_kind','mass')) if gold['model']!='unsupported' else {'status':'unsupported'}
        actual_values={str(s.simplify(s.sympify(row['exact']))) for row in result.get('solutions',[])}
        expected_values={str(s.simplify(s.sympify(row['exact']))) for row in expected.get('solutions',[])}
        record.update({'status':result['status'],'correct':gold['model']==prediction['model'] and prediction['roles']==gold['roles'] and result.get('verified') is True and bool(actual_values) and actual_values==expected_values})
    records.append(record)
accepted=[row for row in records if row['accepted']]
result={'n':len(records),'accepted_supported':len(accepted),'accepted_supported_correct':sum(row['correct'] for row in accepted),'all_accepted_supported_correct':all(row['correct'] for row in accepted),'teacher_cache_cases':len(cache),'rows':records}
(run/'end_to_end.json').write_text(json.dumps(result,ensure_ascii=False,indent=2),encoding='utf-8')
print(json.dumps({key:value for key,value in result.items() if key!='rows'}),flush=True)
assert result['all_accepted_supported_correct'],'Do not activate a candidate with incorrect accepted final answers'
