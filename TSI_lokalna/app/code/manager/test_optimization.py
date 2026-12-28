import os
from pathlib import Path
import random

import pytest
import sympy as sp

from text_model import formulate,run_story


RECT_MAX='Prostokąt ma obwód 40 cm. Wyznacz największe pole.'
RECT_MIN='Prostokąt ma obwód 40 cm. Wyznacz najmniejsze pole.'
BOX='Z arkusza o wymiarach 30 cm na 20 cm wycina się w rogach jednakowe kwadraty i zagina boki, tworząc pudełko bez pokrywki. Wyznacz największą objętość.'
SQUARES_MIN='Suma dwóch liczb rzeczywistych wynosi 10. Wyznacz najmniejszą sumę ich kwadratów.'
SQUARES_MAX='Suma dwóch liczb rzeczywistych wynosi 10. Wyznacz największą sumę ich kwadratów.'


@pytest.mark.parametrize('text,status,value',[
    (RECT_MAX,'optimized','100'),(RECT_MIN,'no_optimum','0'),
    (SQUARES_MIN,'optimized','50'),(SQUARES_MAX,'no_optimum','oo'),
    ('Funkcja celu f(x) = x^2 - 6*x + 13. Wyznacz minimum na przedziale domkniętym od 0 do 10.','optimized','4'),
    ('Funkcja celu f(x) = x^2 - 6*x + 13. Wyznacz maksimum na przedziale domkniętym od 0 do 10.','optimized','53'),
    ('Funkcja celu f(x) = x^2 - 6*x + 13. Wyznacz minimum na przedziale domkniętym od 0 do 1.','optimized','8'),
    ('Funkcja celu f(x) = x^2 + 0*x + 0. Wyznacz maksimum na przedziale domkniętym od -1 do 1.','optimized','1'),
    ('Funkcja celu f(x) = 0*x^2 + 0*x + 5. Wyznacz minimum na przedziale domkniętym od 0 do 10.','optimized','5'),
    ('Funkcja celu f(x) = 0*x^2 + 2*x + 1. Wyznacz minimum na przedziale domkniętym od 0 do 5.','optimized','1'),
    ('Funkcja celu f(x) = x^2 + 0*x + 0. Wyznacz minimum na przedziale domkniętym od 2 do 2.','optimized','4'),
])
def test_exact_optima(text,status,value):
    result=formulate(text)
    assert result['status']==status
    assert result['optimal_value']==value
    assert result['attained'] is (status=='optimized')


def test_open_edges_are_not_solutions():
    result=formulate(RECT_MIN)
    assert result['solutions']==[]
    assert all(not b['included'] for b in result['boundaries'])
    assert 'wykluczonym brzegu' in result['reason']


def test_closed_endpoint_can_be_global_optimum():
    r=formulate('Funkcja celu f(x) = x^2 - 6*x + 13. Wyznacz minimum na przedziale domkniętym od 0 do 1.')
    assert r['solutions']==[{'x':'1'}]
    assert r['rejected_critical_points'][0]['x']=='3'


def test_two_endpoints_and_constant_set():
    r=formulate('Funkcja celu f(x) = x^2 + 0*x + 0. Wyznacz maksimum na przedziale domkniętym od -1 do 1.')
    assert {s['x'] for s in r['solutions']}=={'-1','1'}
    r=formulate('Funkcja celu f(x) = 0*x^2 + 0*x + 5. Wyznacz minimum na przedziale domkniętym od 0 do 10.')
    assert r['optimum_set']=='Interval(0, 10)'


def test_box_critical_root_and_dimensions():
    r=formulate(BOX)
    assert r['status']=='optimized' and len(r['solutions'])==1
    height=sp.sympify(r['solutions'][0]['x'])
    assert sp.simplify(height-(25-5*sp.sqrt(7))/3)==0
    assert sp.simplify(sp.sympify(r['solutions'][0]['a'])-(30-2*height))==0
    assert sp.simplify(sp.sympify(r['optimal_value'])-height*(30-2*height)*(20-2*height))==0
    assert len(r['rejected_critical_points'])==1
    assert all(b['value']=='0' and not b['included'] for b in r['boundaries'])


@pytest.mark.parametrize('text,status',[
    ('Prostokąt ma obwód 0 cm. Wyznacz największe pole.','inconsistent'),
    ('Prostokąt ma obwód 40 cm. Wyznacz największe pole. Pierwszy bok ma co najmniej 15 cm.','needs_clarification'),
    ('Funkcja celu f(x) = x^2 - 6*x + 13. Wyznacz minimum na przedziale domkniętym od 10 do 0.','inconsistent'),
    ('Funkcja celu f(x) = sin(x). Wyznacz minimum na przedziale domkniętym od 0 do 10.','needs_clarification'),
    ('Wyznacz największe pole.','needs_clarification'),
    ('Suma dwóch liczb wynosi 10. Wyznacz najmniejszą sumę ich kwadratów.','needs_clarification'),
])
def test_missing_or_extra_constraints(text,status):
    assert formulate(text)['status']==status


def numeric_cases():
    rng=random.Random(810731)
    cases=[]
    for _ in range(10):
        side=rng.randint(1,40);total=rng.randint(-30,30)
        cases.append((f'Prostokąt ma obwód {4*side} cm. Wyznacz największe pole.',str(side**2)))
        cases.append((f'Suma dwóch liczb rzeczywistych wynosi {total}. Wyznacz najmniejszą sumę ich kwadratów.',str(sp.Rational(total**2,2))))
        cases.append((f'Funkcja celu f(x) = x^2 - {2*side}*x + {side**2+3}. Wyznacz minimum na przedziale domkniętym od 0 do {2*side}.','3'))
    return cases


@pytest.mark.parametrize('text,value',numeric_cases())
def test_numeric_variants(text,value):
    assert formulate(text)['optimal_value']==value


@pytest.mark.parametrize('text',[
    RECT_MAX,RECT_MIN,BOX,SQUARES_MIN,SQUARES_MAX,
    'Funkcja celu f(x) = x^2 - 6*x + 13. Wyznacz minimum na przedziale domkniętym od 0 do 1.',
    'Funkcja celu f(x) = 0*x^2 + 0*x + 5. Wyznacz minimum na przedziale domkniętym od 0 do 10.',
])
def test_existing_validator_checks_derivative_and_roots(text,tmp_path):
    adapter=Path(os.environ.get('TSI_STORY_ADAPTER',str(Path(__file__).resolve().parents[1]/'tsi_core'/'manager_math.py')))
    r=run_story(text,tmp_path,adapter_path=adapter)
    assert r['validator_agrees']
    assert (tmp_path/'optimization_result.json').exists()
