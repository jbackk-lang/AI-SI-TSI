import json
from pathlib import Path
import pytest
from fractions import Fraction as F
from geometry_properties import answer,feasible,atom
from text_model import run_story
HERE=Path(__file__).parent
ACCEPT=json.loads((HERE/'geometry_properties_holdout_2026-10-17.json').read_text(encoding='utf-8'))
FRESH=json.loads((HERE/'geometry_properties_fresh_2026-10-17.json').read_text(encoding='utf-8'))
@pytest.mark.parametrize('row',ACCEPT['cases']+FRESH['cases'])
def test_quantified_properties_end_to_end(row,tmp_path):
 r=run_story(row['text'],tmp_path)
 assert r['status']=='answered'
 assert len(r['answers'])==1 and r['answers'][0]['truth'] is row['expected_truth']
@pytest.mark.parametrize('text',[r['text'] for r in ACCEPT['clarification_controls']]+FRESH['controls'])
def test_incomplete_or_invalid_questions_never_become_answers(text,tmp_path):
 r=run_story(text,tmp_path)
 assert not any(a.get('truth') is not None for a in r.get('answers',[]))
 assert r['status'] in ('needs_clarification','unsupported','needs_input','partly_answered')
@pytest.mark.parametrize('n',[1,30,59,60,61,89,90,91,120,179,180,181])
def test_maximum_angle_new_boundaries(n):
 r=answer(f'Czy trójkąt może mieć największy kąt równy {n}°?')
 assert r['truth'] is (60<=n<180)
 if r.get('witness'):
  angles=list(map(F,r['witness']['angles_degrees']))
  assert sum(angles)==180 and min(angles)>0 and max(angles)==n
@pytest.mark.parametrize('text,truth',[
 ('Czy każdy trójkąt równoboczny nie jest równoramienny?',False),
 ('Czy każdy trójkąt prostokątny musi mieć dokładnie jeden kąt prosty?',True),
 ('Czy każdy trójkąt musi mieć dokładnie jeden kąt prosty?',False),
 ('Czy trójkąt rozwartokątny nie może być prostokątny?',True),
 ('Czy każdy kwadrat nie jest rombem?',False),
 ('Czy każdy romb nie jest kwadratem?',False),
 ('Czy trójkąt równoboczny ma środek symetrii?',False),
 ('Czy istnieje trójkąt prostokątny, który ma oś symetrii?',True)])
def test_quantifier_scope_and_negation(text,truth):assert answer(text)['truth'] is truth
@pytest.mark.parametrize('extra',[' i pole równe 5',' jeżeli zmienimy długości',' z rysunku',' i warunek dodatkowy'])
def test_entire_extra_condition_is_retained(extra):assert answer('Czy każdy romb ma równe przekątne'+extra+'?') is None
def test_worksheet_choices_and_unknown_option(tmp_path):
 text='Zaznacz wszystkie prawidłowe odpowiedzi. Trójkąt prostokątny może być\nrównoramienny.\nrównoboczny.\nróżnoboczny.'
 r=run_story(text,tmp_path);assert r['status']=='answered'
 assert [a['truth'] for a in r['answers']]==[True,False,True]
 r=run_story(text+'\nmagiczny.',tmp_path)
 assert r['status']=='partly_answered' and r['issues']
def test_exact_elimination_strict_boundary():
 assert feasible([atom([1],0,True),atom([-1],0)],1) is None
 assert feasible([atom([1],0),atom([-1],0)],1)==[F(0)]
 assert feasible([atom([-1],-2,True),atom([1],3,True)],1)==[F(5,2)]
