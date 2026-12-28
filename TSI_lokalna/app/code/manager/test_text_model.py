from pathlib import Path
import random
import os

import pytest
import sympy as sp

from text_model import formulate, run_story


@pytest.mark.parametrize('text,expected',[
    ('Suma dwóch liczb wynosi 30. Pierwsza jest o 10 większa od drugiej. Zapisz równania.', {'x':'20','y':'10'}),
    ('Dwie liczby mają sumę 30. Pierwsza jest dwa razy tak duża jak druga.', {'x':'20','y':'10'}),
    ('Prostokąt ma obwód 30 cm. Długość jest o 3 cm większa od szerokości.', {'x':'9','y':'6'}),
    ('Kupiono 3 jednakowe zeszyty i długopis za 5 zł. Zapłacono 20 zł. Ile kosztuje zeszyt?', {'x':'5'}),
    ('Suma dwóch liczb wynosi 3,5. Pierwsza jest o 0,5 większa od drugiej.', {'x':'2','y':'3/2'}),
])
def test_examples(text,expected):
    result=formulate(text)
    assert result['status']=='modeled'
    assert result['solutions']==[expected]
    assert all(all(r=='0' for r in c['residuals']) and c['domain_valid'] for c in result['substitution_checks'])


@pytest.mark.parametrize('text,status',[
    ('Dwie liczby mają sumę 30. Jedna jest dwa razy większa od drugiej.','needs_clarification'),
    ('Suma dwóch liczb wynosi 30.','needs_clarification'),
    ('Prostokąt ma obwód 30 cm.','needs_clarification'),
    ('Prostokąt ma obwód 30 cm. Długość jest o 3 m większa od szerokości.','needs_clarification'),
    ('Suma dwóch liczb wynosi 30. Pierwsza jest o 10 większa od drugiej. Pierwsza wynosi 5.','needs_clarification'),
    ('Kupiono 3 jednakowe zeszyty i długopis za 20 zł. Zapłacono 5 zł.','inconsistent'),
    ('Kupiono 0 jednakowe zeszyty i długopis za 5 zł. Zapłacono 20 zł.','inconsistent'),
    ('Prostokąt ma obwód 10 cm. Długość jest o 20 cm większa od szerokości.','inconsistent'),
    ('Suma dwóch liczb wynosi 30. Pierwsza jest o -10 większa od drugiej.','inconsistent'),
    ('Oblicz pochodną funkcji sin(x).','unsupported'),
    ('__import__("os").system("echo bad")','unsupported'),
    ('','needs_input'),
])
def test_refusals(text,status):
    result=formulate(text)
    assert result['status']==status
    assert not result.get('validator')


def generated_cases():
    rng=random.Random(470213)
    rows=[]
    for _ in range(15):
        y,d,k,q,fixed=rng.randint(1,80),rng.randint(0,30),rng.randint(1,8),rng.randint(1,12),rng.randint(0,25)
        rows.extend([
            (f'Suma dwóch liczb wynosi {2*y+d}. Pierwsza jest o {d} większa od drugiej.',{'x':str(y+d),'y':str(y)}),
            (f'Suma dwóch liczb wynosi {(k+1)*y}. Pierwsza jest {k} razy tak duża jak druga.',{'x':str(k*y),'y':str(y)}),
            (f'Prostokąt ma obwód {2*(2*y+d)} cm. Długość jest o {d} cm większa od szerokości.',{'x':str(y+d),'y':str(y)}),
            (f'Kupiono {q} jednakowe zeszyty i długopis za {fixed} zł. Zapłacono {q*y+fixed} zł.',{'x':str(y)}),
        ])
    return rows


@pytest.mark.parametrize('text,expected',generated_cases())
def test_parameter_variants(text,expected):
    result=formulate(text)
    assert result['status']=='modeled' and result['solutions']==[expected]


@pytest.mark.parametrize('text',[
    'Suma dwóch liczb wynosi 30. Pierwsza jest o 10 większa od drugiej.',
    'Suma dwóch liczb wynosi 30. Pierwsza jest dwa razy tak duża jak druga.',
    'Prostokąt ma obwód 30 cm. Długość jest o 3 cm większa od szerokości.',
    'Kupiono 3 jednakowe zeszyty i długopis za 5 zł. Zapłacono 20 zł.',
])
def test_existing_validator_agrees(text,tmp_path):
    adapter=Path(os.environ.get('TSI_STORY_ADAPTER',str(Path(__file__).resolve().parents[1]/'tsi_core'/'manager_math.py')))
    result=run_story(text,tmp_path,adapter_path=adapter)
    assert result['validator_agrees'] and result['status']=='modeled'
