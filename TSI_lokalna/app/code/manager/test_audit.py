import pytest
from reasoning_audit import audit

@pytest.mark.parametrize('before,after,counter,lost,gained',[
 ('x*(x-1)=0','x-1=0','0','{0}','EmptySet'),
 ('x=1','x^2=1','-1','EmptySet','{-1}'),
 ('(x^2-1)/(x-1)=0','x+1=0',None,'EmptySet','EmptySet'),
 ('(x-1)/(x-1)=1','1=1','1','EmptySet','{1}'),
 ('x=0','x/x=1','0','{0}','Union(Interval.open(-oo, 0), Interval.open(0, oo))'),
])
def test_transition(before,after,counter,lost,gained):
 r=audit({'steps':before+'\n'+after})
 row=r['records'][0]
 assert row['lost_solutions']==lost
 if before!='x=0':assert row['introduced_solutions']==gained
 if counter is None:assert row['status']=='confirmed'
 else:assert row['status']=='refuted' and row['counterexample']['x']==counter

@pytest.mark.parametrize('steps',[
 '2*x+4=10\nx+2=5\nx=3',
 'x^2-1=0\n(x-1)*(x+1)=0',
 'x/2=1\nx=2',
 'x^2+1=0\n2*x^2+2=0',
 'x=1\nx+2=3',
])
def test_valid_steps(steps):assert audit({'steps':steps})['status']=='confirmed'

def test_positive_assumption():
 assert audit({'steps':'x=1\nx^2=1','domain':'positive'})['status']=='confirmed'

def test_first_error():
 r=audit({'steps':'2*x=2\nx=1\nx^2=1\nx^2-1=0'})
 assert r['first_invalid_step']==3 and r['records'][0]['status']=='confirmed'

@pytest.mark.parametrize('equation,domain,status',[
 ('sqrt(x^2)=x','real','refuted'),
 ('sqrt(x^2)=x','nonnegative','confirmed'),
 ('(x+1)^2=x^2+2*x+1','real','confirmed'),
 ('x/x=1','real','unknown'),
 ('x/x=1','nonzero','confirmed'),
 ('sin(x)^2+cos(x)^2=1','real','confirmed'),
 ('log(x)=log(x)','real','unknown'),
])
def test_identities(equation,domain,status):
 assert audit({'mode':'identity','steps':equation,'domain':domain})['status']==status

def test_unknown_not_a_proof():
 assert audit({'steps':'sin(x)=0\nsin(2*x)=0'})['status']=='unknown'

@pytest.mark.parametrize('text',['x=1',"__import__('os')=1\nx=1",'x=1\nx=2\nx=3\nx=4\nx=5\nx=6\nx=7\nx=8\nx=9\nx=10\nx=11','1/0=1\nx=1','y=1\nx=1','x==1\nx=1'])
def test_bad_input(text):
 with pytest.raises(ValueError):audit({'steps':text})

@pytest.mark.parametrize('a',range(-5,6))
def test_numeric_family(a):
 r=audit({'steps':f'2*x+{a}=4\nx={(4-a)}/2'})
 assert r['status']=='confirmed'
