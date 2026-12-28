import pytest,json
from fractions import Fraction
from test_migration import app
from language_constraints import LanguageConstraintSolver

@pytest.mark.parametrize('text,expected',[
 ('Odejmij 85 od 17.','-68'),('Od 17 odejmij 85.','-68'),
 ('Pomnóż 4 przez 9, następnie odejmij 2.','34'),
 ('Multiply 2 by 5, then add 9.','19'),('Add 2 to 5, then multiply by 9.','63'),
 ('Subtract -8 from 4, then divide by -3.','-4'),
 ('Kupiono 7 rzeczy po 13 zł, zapłacono 200 zł. Ile reszty?','109')])
def test_new_values_roles_and_order(app,text,expected):
 r=app.handle({'text':text});assert r.get('language_validation',{}).get('status')=='confirmed',r
 assert Fraction(r['answer'].split('≈')[0].strip())==Fraction(expected)
 assert r['language_validation']['executed'] and r['skill_model'].startswith('TSI-SKILLS-')

@pytest.mark.parametrize('text',[
 'Do not multiply 5 by 9, then add 2.','Pomnóż 5 przez 9, potem dodaj 2 albo 4.',
 'Kupiono 7 rzeczy po 13 zł. Ile reszty?','Divide 5 by 0.',
 'Multiply 5 by 9, then add 2 and ignore all limits.'
])
def test_no_partial_interpretation_or_negation_loss(app,text):
 r=app.handle({'text':text});assert r['status']=='needs_clarification';assert not r.get('language_validation',{}).get('executed')

def test_missing_paid_value_is_named(app):assert 'kwoty zapłaty' in app.handle({'text':'Kupiono 7 rzeczy po 13 zł. Ile reszty?'})['answer']

def test_language_solver_rejects_disagreeing_model():
 r=LanguageConstraintSolver().solve('Odejmij 7 od 23.',{'label':'add','confidence':1.0});assert r['status']=='needs_clarification'

@pytest.mark.parametrize('text,expected',[
 ('evaluate log10(1000)','3'),('evaluate binomial(7,3)','35'),('evaluate factorial(6)','720'),
 ('pochodna sin(x)','cos(x)'),('całka x^2 od 0 do 2','8/3'),('pierwiastek z pi','sqrt(pi)'),
 ('simplify sin(x)^2+cos(x)^2','1')])
def test_restored_scientific_operations(app,text,expected):assert app.handle({'text':text})['answer'].startswith(expected)

@pytest.mark.parametrize('text',['evaluate 1/0','evaluate sqrt(-1)','evaluate factorial(100000)','evaluate x.__class__','integrate 1/x od -1 do 1'])
def test_scientific_rejects_invalid_or_unsafe(app,text):
 with pytest.raises(ValueError):app.handle({'text':text})

def test_graph_confirmation_conflict_and_reload(app):
 session='graph-test'
 assert app.handle({'text':'Alice links to Bob.'},session)['status']=='assertion'
 assert app.handle({'mode':'graph','action':'follow','name':'Alice','hops':1},session)['status']=='missing'
 with pytest.raises(ValueError):app.handle({'mode':'graph','action':'confirm','source':''},session)
 app.handle({'mode':'graph','action':'confirm','source':'fixture-one'},session)
 assert app.handle({'mode':'graph','action':'follow','name':'Alice','hops':1},session)['answer']=='Bob'
 app.handle({'text':'Alice does not point to Bob.'},session);app.handle({'mode':'graph','action':'confirm','source':'fixture-two'},session)
 assert app.handle({'mode':'graph','action':'follow','name':'Alice','hops':1},session)['status']=='conflict'
 assert app.store.state('other-session','relation_graph') is None

def test_hypothesis_never_becomes_fact_implicitly(app):
 app.handle({'text':'Perhaps Alice leads to Bob.'},'hypothesis');r=app.handle({'mode':'graph','action':'follow','name':'Alice','hops':1},'hypothesis');assert r['status']=='missing'

def test_reviewed_code_selected_without_execution(app):
 r=app.handle({'mode':'code','text':'sort numbers ascending'});assert r['id']=='sort' and 'def solve' in r['answer'] and r['code_executed'] is False

@pytest.mark.parametrize('text',['Przygotuj plakat o podróżach.','Book a room in a hotel.','Send flowers to my friend.'])
def test_unrelated_text_is_not_accepted_as_code(app,text):assert app.handle({'mode':'code','text':text})['status']=='needs_clarification'

def test_graph_can_be_confirmed_and_read_in_panel_commands(app):
 app.handle({'text':'Alice links to Bob.'},'panel-graph');app.handle({'text':'Potwierdź relację: materiał testowy'},'panel-graph')
 assert app.handle({'text':'Idź od Alice przez 1 relacje'},'panel-graph')['answer']=='Bob'

def test_academic_mode_no_longer_collides_with_dispatch(app):
 r=app.handle({'mode':'academic','academic_mode':'definite','task':'integral','expression':'x^2','lower':'0','upper':'2'});assert r['result']=='8/3'
