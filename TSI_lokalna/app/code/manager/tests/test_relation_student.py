import copy
import torch
from relation_student import RelationStudent,batch,predict,features,constrained_predict,MODELS_LIST,ROLES

TABLE={'rows':[{'label':'Liczba moli','value':'100','unit':'mmol'},{'label':'Objętość roztworu','value':'500','unit':'ml'},{'label':'Stężenie molowe','value':'','unit':'mol/l'}]}

def test_permutation_equivariance():
    torch.manual_seed(123);model=RelationStudent()
    a=predict(model,[TABLE])[0]
    permuted={'rows':[TABLE['rows'][i] for i in (2,0,1)]}
    b=predict(model,[permuted])[0]
    assert a['model']==b['model']
    assert [a['roles'][i] for i in (2,0,1)]==b['roles']
    assert abs(a['confidence']-b['confidence'])<1e-6

def test_numeric_values_are_not_hidden_labels():
    changed=copy.deepcopy(TABLE);changed['rows'][0]['value']='123456'
    assert torch.equal(batch([TABLE])[0],batch([changed])[0])
    changed['model']='wrong';changed['roles']=['wrong']*3
    assert torch.equal(batch([TABLE])[0],batch([changed])[0])

def test_equivalent_scales_have_same_dimensions():
    a={'label':'Droga','value':'2','unit':'km'}
    b={'label':'Droga','value':'2000','unit':'m'}
    assert torch.equal(features(a),features(b))

def test_dimensions_override_incompatible_neural_route():
    model=RelationStudent()
    with torch.no_grad():
        for parameter in model.parameters():parameter.zero_()
        model.family.bias[MODELS_LIST.index('rectangle')]=10
        model.family.bias[-1]=-30
    table={'rows':[{'label':'droga','value':'120','unit':'km'},{'label':'czas','value':'2','unit':'h'},{'label':'prędkość','value':'','unit':'km/h'}]}
    result=constrained_predict(model,[table])[0]
    assert result['raw']['model']=='rectangle'
    assert result['model']=='motion' and result['roles']==['distance','time','speed']
    assert result['confidence']>.99

def test_ambiguous_bindings_remain_uncertain():
    model=RelationStudent()
    with torch.no_grad():
        for parameter in model.parameters():parameter.zero_()
        model.family.bias[MODELS_LIST.index('sum')]=20
        model.family.bias[-1]=-30
    table={'rows':[{'label':'ilość','value':'2','unit':'kg'},{'label':'ilość','value':'5','unit':'kg'},{'label':'ilość','value':'','unit':'kg'}]}
    result=constrained_predict(model,[table])[0]
    assert result['confidence']<.9

def test_clarification_identifies_values_without_loading_weights(tmp_path,monkeypatch):
    import hashlib,json,relation_student
    checkpoint=tmp_path/'stub.pt';checkpoint.write_bytes(b'not loaded')
    manifest={'checkpoint':'stub.pt','sha256':hashlib.sha256(checkpoint.read_bytes()).hexdigest(),'model_ids':MODELS_LIST,'role_ids':ROLES,'feature_width':512}
    (tmp_path/'relation_student_manifest.json').write_text(json.dumps(manifest),encoding='utf-8')
    monkeypatch.setattr(relation_student,'__file__',str(tmp_path/'relation_student.py'))
    rows=[{'label':'ilość','value':value,'unit':'kg'} for value in ('2','5','')]
    result=relation_student.run_student({'rows':rows})
    assert result['status']=='needs_input'
    assert [issue['input'] for issue in result['issues']]==['2 kg','5 kg','(szukana wartość) kg']
    assert result['learned_inference'] is False
