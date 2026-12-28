"""New numeric/unit compositions, separate from language generalization claims."""
import json
from pathlib import Path
import torch
import sympy as s
from relations import MODELS,UNITS,BASE,solve_relation
from physical_units import typed_factor
from relation_student import RelationStudent,constrained_predict
from train_relation_student import TARGETS

stage=Path(__file__).parent;run=stage/'student_run';report=json.loads((run/'report.json').read_text(encoding='utf-8'))
model=RelationStudent();model.load_state_dict(torch.load(run/'candidate.pt',weights_only=True)['weights']);torch.set_num_threads(1)
units={'length':'mm','area':'cm²','volume':'ml','time':'min','speed':'cm/s','mass':'g','density':'g/cm³','flow':'l/min','amount':'mmol','concentration':'mmol/l','molar_mass':'g/mol','molality':'mmol/kg','count':'szt.','money':'gr','rate':'%','scalar':'1'}
records=[]
for family,spec in MODELS.items():
    quantity_kind='volume' if family=='ratio' else 'mass';target=TARGETS[family]
    target_kind=spec['fields'][target]['kind'];target_kind=quantity_kind if target_kind=='quantity' else target_kind
    for multiplier in (s.Integer(2),s.Rational(3,2),s.Rational(7,3)):
        rows=[];givens={};modified=False
        for role,(value,unit) in spec['defaults'].items():
            kind=spec['fields'][role]['kind'];kind=quantity_kind if kind=='quantity' else kind
            value=s.Rational(value)*typed_factor(unit,kind,UNITS)
            if not modified and kind not in ('count','rate') and value!=0 and (family!='sum' or role=='total'):value*=multiplier;modified=True
            output=units[kind];value/=typed_factor(output,kind,UNITS)
            row={'label':spec['fields'][role]['label'],'value':str(value),'unit':output};rows.append(row);givens[role]={'value':str(value),'unit':output}
        rows.append({'label':spec['fields'][target]['label'],'value':'','unit':units[target_kind]});rows.reverse()
        expected=solve_relation({'model':family,'target':target,'givens':givens,'output_unit':units[target_kind],'quantity_kind':quantity_kind})
        assert expected['status']=='solved',(family,expected)
        prediction=constrained_predict(model,[{'rows':rows}])[0]
        actual=None
        try:
            mapping={role:row for role,row in zip(prediction['roles'],rows)}
            predicted_target=next(role for role,row in mapping.items() if not row['value'])
            actual=solve_relation({'model':prediction['model'],'target':predicted_target,'givens':{role:{'value':row['value'],'unit':row['unit']} for role,row in mapping.items() if row['value']},'output_unit':units[target_kind],'quantity_kind':quantity_kind})
            correct=actual.get('verified') and prediction['model']==family and s.simplify(s.sympify(actual['solutions'][0]['exact'])-s.sympify(expected['solutions'][0]['exact']))==0
        except (ValueError,KeyError,IndexError,StopIteration):correct=False
        records.append({'family':family,'multiplier':str(multiplier),'correct':bool(correct),'confidence':min([prediction['confidence']]+prediction['role_confidences']),'prediction':prediction,'input':rows,'expected':expected['solutions'],'actual':actual.get('solutions') if actual else None})
result={'n':len(records),'correct':sum(row['correct'] for row in records),'scope':'New numbers and mixed unit scales with known field names. Not an independent language test. No model/threshold selection.','rows':records}
(run/'fresh_cases.json').write_text(json.dumps(result,ensure_ascii=False,indent=2),encoding='utf-8')
print(json.dumps({k:v for k,v in result.items() if k!='rows'},ensure_ascii=False),flush=True)
