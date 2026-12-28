import json
import os
from pathlib import Path
import random

import pytest
import sympy as sp

from text_model import formulate, run_story


def assignments(result):
    return {tuple(sorted(row.items())) for row in result['solutions']}


def expected(*rows):
    return {tuple(sorted({k:str(v) for k,v in row.items()}.items())) for row in rows}


@pytest.mark.parametrize('text,answer',[
    ('Pole prostokąta wynosi 48 cm². Jeden bok jest o 2 cm dłuższy od drugiego.',expected({'x':8,'y':6})),
    ('Jeden bok prostokąta jest o 2 cm dłuższy od drugiego. Pole wynosi 48 cm².',expected({'x':8,'y':6})),
    ('Prostokąt ma pole 2,5 m². Długość jest o 1,5 m większa od szerokości.',expected({'x':'5/2','y':1})),
    ('Prostokąt ma pole 2,5 m². Długość jest o 0,5 m większa od szerokości.',expected({'x':'1/4 + sqrt(41)/4','y':'-1/4 + sqrt(41)/4'})),
    ('Dwie liczby mają sumę 13 i iloczyn 40.',expected({'x':5,'y':8},{'x':8,'y':5})),
    ('Suma dwóch liczb rzeczywistych jest równa 13, a ich iloczyn jest równy 40.',expected({'x':5,'y':8},{'x':8,'y':5})),
    ('Suma dwóch liczb wynosi 10. Ich iloczyn wynosi 25.',expected({'x':5,'y':5})),
    ('Iloczyn dwóch kolejnych liczb całkowitych wynosi 12.',expected({'x':-4,'y':-3},{'x':3,'y':4})),
    ('Dwie kolejne dodatnie liczby całkowite mają iloczyn 12.',expected({'x':3,'y':4})),
    ('Iloczyn dwóch kolejnych liczb całkowitych wynosi 0.',expected({'x':-1,'y':0},{'x':0,'y':1})),
])
def test_quadratic_models(text,answer):
    result=formulate(text)
    assert result['status']=='modeled'
    assert assignments(result)==answer
    assert result['quadratic']['a']=='1'
    assert all(all(r=='0' for r in c['residuals']) for c in result['substitution_checks'])


@pytest.mark.parametrize('text,status',[
    ('Pole prostokąta wynosi 0 cm². Jeden bok jest o 2 cm dłuższy od drugiego.','inconsistent'),
    ('Pole prostokąta wynosi -48 cm². Jeden bok jest o 2 cm dłuższy od drugiego.','inconsistent'),
    ('Dwie liczby mają sumę 2 i iloczyn 5.','inconsistent'),
    ('Iloczyn dwóch kolejnych liczb całkowitych wynosi 3.','inconsistent'),
    ('Dwie kolejne dodatnie liczby całkowite mają iloczyn 0.','inconsistent'),
    ('Pole prostokąta wynosi 48 cm². Jeden bok jest o 2 m dłuższy od drugiego.','needs_clarification'),
    ('Pole prostokąta wynosi 48 cm². Jeden bok jest o 2 cm dłuższy od drugiego. Dłuższy bok ma 9 cm.','needs_clarification'),
    ('Pole prostokąta wynosi 48 cm².','needs_clarification'),
    ('Dwie liczby mają sumę 13 i iloczyn 40. Pierwsza jest większa.','needs_clarification'),
    ('Iloczyn dwóch liczb całkowitych wynosi 12.','needs_clarification'),
])
def test_domain_and_extra_conditions(text,status):
    result=formulate(text)
    assert result['status']==status
    if status=='needs_clarification':assert not result.get('equations')


def variants():
    rng=random.Random(583221)
    cases=[]
    for _ in range(20):
        a=rng.randint(1,50);b=a+rng.randint(1,30)
        cases.extend([
            (f'Pole prostokąta wynosi {a*b} cm². Jeden bok jest o {b-a} cm dłuższy od drugiego.',expected({'x':b,'y':a})),
            (f'Dwie liczby mają sumę {a+b} i iloczyn {a*b}.',expected({'x':a,'y':b},{'x':b,'y':a})),
            (f'Iloczyn dwóch kolejnych liczb całkowitych wynosi {a*(a+1)}.',expected({'x':a,'y':a+1},{'x':-a-1,'y':-a})),
        ])
    return cases


@pytest.mark.parametrize('text,answer',variants())
def test_unseen_numeric_parameters(text,answer):
    result=formulate(text)
    assert result['status']=='modeled' and assignments(result)==answer


@pytest.mark.parametrize('text,algebraic_count,accepted_count',[
    ('Pole prostokąta wynosi 48 cm². Jeden bok jest o 2 cm dłuższy od drugiego.',2,1),
    ('Dwie liczby mają sumę 13 i iloczyn 40.',2,2),
    ('Suma dwóch liczb wynosi 10. Ich iloczyn wynosi 25.',1,1),
    ('Dwie kolejne dodatnie liczby całkowite mają iloczyn 12.',2,1),
    ('Iloczyn dwóch kolejnych liczb całkowitych wynosi 3.',2,0),
    ('Dwie liczby mają sumę 2 i iloczyn 5.',2,0),
    ('Prostokąt ma pole 2,5 m². Długość jest o 0,5 m większa od szerokości.',2,1),
])
def test_existing_validator_and_domain_filter(text,algebraic_count,accepted_count,tmp_path):
    adapter=Path(os.environ.get('TSI_STORY_ADAPTER',str(Path(__file__).resolve().parents[1]/'tsi_core'/'manager_math.py')))
    result=run_story(text,tmp_path,adapter_path=adapter)
    assert result['validator_agrees']
    assert len(result['algebraic_roots'])==algebraic_count
    assert len(result['solutions'])==accepted_count


def test_positive_length_rejection_explained():
    result=formulate('Pole prostokąta wynosi 48 cm². Jeden bok jest o 2 cm dłuższy od drugiego.')
    assert result['quadratic']['discriminant']=='196'
    assert result['rejected_solutions'][0]['solution']=={'x':'-6','y':'-8'}
    assert 'dodatnie' in result['rejected_solutions'][0]['reason']
