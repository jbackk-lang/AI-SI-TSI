import copy,json,subprocess
from pathlib import Path
import pytest
import computation_reports as r

@pytest.fixture
def simple(monkeypatch):
 monkeypatch.setattr(r,'engine',lambda:{'fingerprint':'test','runtime':{'python':'test'}})
 return r.create('story',{'description':'Czy każdy kwadrat jest rombem?'},{'status':'answered','answers':[{'truth':True}],'lesson_case':{'id':'private-session-id'}})

def test_report_integrity_and_replay(simple):
 assert simple['payload']['schema']==r.SCHEMA
 assert 'lesson_case' not in simple['payload']['result']
 assert r.verify(simple,lambda *args:simple['payload']['result'])['status']=='reproduced'

def test_tamper_is_detected_before_any_computation(simple):
 simple['payload']['result']['answers'][0]['truth']=False
 def never(*args):raise AssertionError('must not run')
 assert r.verify(simple,never)['status']=='modified'

def test_rehashed_fake_answer_fails_actual_replay(simple):
 expected=copy.deepcopy(simple['payload']['result'])
 simple['payload']['result']['answers'][0]['truth']=False;simple['sha256']=r.digest(simple['payload'])
 assert r.verify(simple,lambda *args:expected)['status']=='result_changed'

def test_different_engine_never_silently_passes(simple):
 simple['payload']['engine']['fingerprint']='other';simple['sha256']=r.digest(simple['payload'])
 assert r.verify(simple,lambda *args:pytest.fail('must not run'))['status']=='engine_changed'

def test_timeout_has_no_success_claim(simple):
 def timeout(*args):raise subprocess.TimeoutExpired('worker',60)
 assert r.verify(simple,timeout)['status']=='timeout'

@pytest.mark.parametrize('value',[None,[],{}, {'payload':{},'sha256':'bad'}, {'payload':{},'sha256':'bad','extra':1}])
def test_bad_schema_rejected(value):
 with pytest.raises(ValueError):r.verify(value)

@pytest.mark.parametrize('kind,data',[('workspace',{}),('story',{'description':'x','extra':1}),('story',{'description':''}),('story',{'description':1}),('story',{'description':'x'*1001})])
def test_bad_replay_requests_rejected(kind,data):
 with pytest.raises(ValueError):r.request_check(kind,data)

@pytest.mark.parametrize('kind,inputs',[
 ('story',{'description':'Czy każdy romb ma równe przekątne?'}),
 ('academic',{'task':'integral','mode':'indefinite','expression':'x^2','lower':'0','upper':'3'}),
 ('academic',{'task':'matrix','operation':'det','a':[[1,2],[3,4]],'b':[[5],[11]]}),
 ('academic',{'task':'logic','mode':'kleene','operator':'AND','left':'F','right':'U'})])
def test_real_subprocess_report_round_trip(kind,inputs):
 result=r.replay(kind,inputs);report=r.create(kind,inputs,result)
 encoded=json.dumps(report,ensure_ascii=False)
 assert str(r.ROOT) not in encoded and 'C:/Users/' not in encoded and 'C:\\\\Users' not in encoded
 assert r.verify(report)['status']=='reproduced'

def test_canonical_result_is_order_independent():assert r.digest({'b':2,'a':1})==r.digest({'a':1,'b':2})



def test_new_language_bridge_report_replays_actual_larger_writer():
    from computation_reports import replay,create,verify
    request={'description':'Koło ma promień 3 cm. Oblicz pole w cm².'}
    result=replay('language_bridge',request)
    assert result['status']=='solved' and result['answers'][0]['meaning']['exact']=='9*pi'
    assert verify(create('language_bridge',request,result))['status']=='reproduced'

def test_language_bridge_report_rejects_extra_conditions_in_payload():
    from computation_reports import request_check
    import pytest
    with pytest.raises(ValueError):request_check('language_bridge',{'description':'tekst','ignore_conditions':True})
