import pytest
from equation_commands import run

@pytest.mark.parametrize('equation,expected',[
 ('2(x-1)-3(4-x)=x+2','4'),('2x+3=7','2'),('2x-3=7','5'),
 ('-2x+3=7','-2'),('x/3+2=5','9'),('2(x-1)=3x+4','-6'),
])
def test_explicit_equation_in_whole_command(equation,expected):
    r=run('Rozwiąż równanie '+equation+'.')
    assert r['verified'] and r['solutions']==[{'x':expected}]

def test_proof_obligation_true():
    r=run('Wykaż, że równanie (2x-3)/4-(x+1/2)/10+3/5=(3x+5(x-1))/20 nie ma rozwiązań.')
    assert r['claim_verified'] and r['solution_set']=='EmptySet'

def test_proof_obligation_false():
    r=run('Wykaż, że równanie 2x=2 nie ma rozwiązań.')
    assert r['claim_verified'] is False and r['status']=='inconsistent' and r['solutions']==[{'x':'1'}]

def test_identity():assert run('Rozwiąż równanie x+1=x+1.')['solution_set']=='Reals'

@pytest.mark.parametrize('text',[
 'Rozwiąż równanie 2x=2 i przyjmij x>5.',
 'Rozwiąż równanie 2x=2. Oblicz jeszcze pole.',
 'Rozwiąż równanie 1/x=2.',
 'Rozwiąż równanie x^2=2.',
])
def test_unknown_condition_and_other_domains_not_discarded(text):assert run(text) is None
