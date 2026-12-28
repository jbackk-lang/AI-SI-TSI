import sys
from pathlib import Path
import pytest
ROOT=Path(__file__).resolve().parents[3]
sys.path.insert(0,str(ROOT/'code/manager'))
from study_support import check
from academic import expression

@pytest.mark.parametrize('f,F',[('x^2','x^3/3+C'),('sin(x)','-cos(x)+C'),('2*x+3','x^2+3*x+7'),('exp(x)','exp(x)'),('x²',' x³/3 + C ')])
def test_correct_antiderivatives(f,F):assert check({'mode':'primitive','expression':f,'candidate':F})['status']=='confirmed'

@pytest.mark.parametrize('f,F',[('x^2','x^3'),('sin(x)','cos(x)'),('0','C*x')])
def test_wrong_antiderivatives(f,F):
 r=check({'mode':'primitive','expression':f,'candidate':F});assert r['status']=='refuted' and r['counterexample']

def test_preserved_domain_and_partial_primitive():
 assert check({'mode':'primitive','expression':'1/x','candidate':'log(x)'})['status']=='partial_domain'
 assert check({'mode':'primitive','expression':'0','candidate':'x/x'})['status']=='partial_domain'

def test_correct_steps():assert check({'mode':'steps','baseline':'2*x+4=10','steps':'2*x+4=10\nx+2=5\nx=3'})['status']=='confirmed'

def test_first_error_with_task_anchor():
 r=check({'mode':'steps','baseline':'x*(x-1)=0','steps':'x-1=0\nx=1'})
 assert r['status']=='refuted' and r['first_issue']['line']==1 and r['category']=='lost_solutions'
 assert '0' in r['first_issue']['lost_solutions']

def test_unrelated_task_not_falsely_accepted():
 r=check({'mode':'steps','baseline':'x^2-13*x+40=0','steps':'2*x=4\nx=2'})
 assert r['status']=='refuted' and r['first_issue']['line']==1

def test_integer_domain_does_not_reject_valid_integer_equivalence():
 r=check({'mode':'steps','domain':'integers','baseline':'x^2=1','steps':'(x^2-1)*(x^2-2)=0'})
 assert r['status']=='confirmed'

@pytest.mark.parametrize('value',['__import__("os")','x.__class__','C[0]','lambda: x'])
def test_candidate_security(value):
 with pytest.raises((ValueError,SyntaxError)):check({'mode':'primitive','expression':'x','candidate':value})

def test_general_calculator_still_rejects_unapproved_symbols():
 with pytest.raises(ValueError):expression('C*x')
