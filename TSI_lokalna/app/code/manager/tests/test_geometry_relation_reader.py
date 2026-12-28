import json
from pathlib import Path
import pytest
from geometry_relation_reader import frame,teach,classify,toggle,status


@pytest.mark.parametrize('subject,object_,relation,factor,truth',[
 ('radius','diameter','longer',2,False),('radius','diameter','shorter',2,True),
 ('diameter','radius','shorter',2,False),('diameter','radius','longer',2,True),
 ('chord','diameter','shorter',None,False),('chord','diameter','longer',None,False),
 ('radius','diameter','shorter',3,False),('diameter','radius','longer',3,False),
 ('radius','diameter','shorter',None,True),('diameter','radius','longer',None,True),
 ('radius','radius','longer',None,False),('chord','chord','longer',None,False),
])
def test_exact_teacher_and_counterexamples(subject,object_,relation,factor,truth):
 r=teach({'subject':subject,'object':object_,'relation':relation,'factor':factor})
 assert r['truth'] is truth and r['verified']
 if not truth:assert r['counterexample']['verified']


@pytest.mark.parametrize('concept,truth',[('radius',True),('diameter',True),('chord',False)])
def test_uniform_lengths(concept,truth):
 assert teach({'subject':concept,'object':concept,'relation':'uniform','factor':None})['truth'] is truth


@pytest.mark.parametrize('text',[
 'Czy promień innego okręgu jest dwa razy krótszy od średnicy okręgu?',
 'Czy promień okręgu nie jest dwa razy krótszy od średnicy okręgu?',
 'Czy promień okręgu jest krótszy od średnicy i cięciwy?',
 'Czy promień okręgu jest trzy razy krótszy od średnicy, jeśli r=3?',
 'Czy wszystkie promienie i cięciwy są jednakowej długości?',
])
def test_extra_conditions_do_not_disappear(text):
 assert classify(text) is None


@pytest.mark.parametrize('text,truth',[
 ('Czy promień okręgu jest dwa razy dłuższy od średnicy okręgu?',False),
 ('Czy promień okręgu jest dwa razy krótszy od średnicy okręgu?',True),
 ('Czy średnica okręgu jest dwa razy krótsza od promienia okręgu?',False),
 ('Czy średnica okręgu jest dwa razy dłuższa od promienia okręgu?',True),
 ('Czy każda cięciwa okręgu jest krótsza od jego średnicy?',False),
 ('Czy wszystkie promienie okręgu są jednakowej długości?',True),
 ('Czy wszystkie cięciwy okręgu są jednakowej długości?',False),
 ('Czy wszystkie średnice okręgu są jednakowej długości?',True),
 ('Czy promień okręgu jest trzy razy krótszy od średnicy okręgu?',False),
 ('Czy średnica okręgu jest cztery razy dłuższa od promienia okręgu?',False),
])
def test_trained_interpretation_and_changed_meaning(text,truth):
 r=classify(text)
 assert r and r['semantic_check'] and r['truth'] is truth,r


def test_control_is_reversible_and_does_not_change_weights(tmp_path):
 control=tmp_path/'control.json'
 before=status(control=control)
 assert before['active']
 toggle(False,control)
 assert not status(control=control)['active']
 assert classify('Czy promień okręgu jest dwa razy krótszy od średnicy okręgu?',control=control) is None
 toggle(True,control)
 assert status(control=control)['active'] and status(control=control)['version']==before['version']


def test_common_questions_include_learned_frame():
 from geometry_questions import answer
 result=answer('Czy promień okręgu jest dwa razy krótszy od średnicy okręgu? Czy każda cięciwa okręgu jest średnicą?')
 assert result['status']=='answered' and len(result['answers'])==2
 assert result['answers'][0]['truth'] is True and result['answers'][0]['semantic_check']
 assert result['answers'][1]['truth'] is False
