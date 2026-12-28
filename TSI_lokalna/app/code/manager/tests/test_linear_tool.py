import pytest
from linear_tool import run
from math_notation import implicit

@pytest.mark.parametrize('text,expected',[
 ('2*x+3=7',['2']),('2x+3=7',['2']),('2(x-1)=3x+4',['-6']),
 ('0.5x+1=3',['4']),('x/3+2=5',['9']),('-2x+3=7',['-2']),
 ('x^2-x^2+2x=8',['4']),('2x+3=8',['5/2'])])
def test_exact_linear_variants(text,expected):
 r=run({'instruction':'Rozwiąż równanie','expression':text});assert r['solutions']==expected,r

def test_all_and_no_solutions_differ():
 assert run({'instruction':'Rozwiąż równanie','expression':'x+1=x+1'})['solution_set']=='Reals'
 assert run({'instruction':'Rozwiąż równanie','expression':'x+1=x+2'})['solution_set']=='EmptySet'

@pytest.mark.parametrize('text',['x/x=1','(x*x)/x=2','x**0.5=2','sin(x)=0','1/(x-2)=0','x^2=4'])
def test_other_domains_not_stolen(text):
 assert run({'instruction':'Rozwiąż równanie','expression':text}) is None

def test_unknown_goal_not_stolen():
 assert run({'instruction':'nie rozwiązuj równania','expression':'2x=4'}) is None
 assert run({'instruction':'Pokaż wykres','expression':'2x=4'}) is None

def test_implicit_offset_map():
 t,p=implicit('2x+3');assert t=='2*x+3' and p==[0,1,1,2,3]
 assert implicit('sin(x)+2x')[0]=='sin(x)+2*x'
