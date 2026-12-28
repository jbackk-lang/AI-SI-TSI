"""Independent changes: reversal, simplification, added conditions, scale and domains."""
import pytest
from academic import run
from reasoning_audit import audit
from geometry_stories import run as geometry
from geometry_questions import answer
from number_relations import formulate

@pytest.mark.parametrize('a,b',[(8,5),(5,8),(1,2),(2,1),(1,1),(0,3),(-2,3),(-3,-2)])
def test_changed_numbers_order_sign_and_extra_relation(a,b):
 from fractions import Fraction
 ratio=str(Fraction(a,b))
 text=f'Dwie liczby mają różnicę {a-b} i iloczyn {a*b} oraz iloraz {ratio}.'
 r=formulate(text)
 assert r['status']=='modeled',r
 assert {'x':str(a),'y':str(b)} in r['solutions'],r
 assert all(all(v=='0' for v in row['residuals']) for row in r['substitution_checks'])

@pytest.mark.parametrize('text',[
 'Dwie liczby mają sumę 13.',
 'Dwie liczby mają iloczyn 40.',
 'Dwie liczby mają różnicę 13.',
 'Dwie liczby mają iloraz 2.',
])
def test_removed_condition_does_not_invent_second(text):
 r=formulate(text);assert r['status']=='needs_clarification',r

@pytest.mark.parametrize('before,after',[
 ('x*(x-1)=0','x+1=0'),('x=1','x^2=1'),('x^2=1','x=1'),
 ('x=0','x/x=1'),('x/x=1','x=0'),
])
def test_reverse_invalid_step_preserves_refutation(before,after):
 for a,b in [(before,after),(after,before)]:
  assert audit({'steps':a+'\n'+b})['status']=='refuted'

@pytest.mark.parametrize('domain,expected',[('real','refuted'),('positive','confirmed'),('nonnegative','confirmed'),('nonzero','refuted')])
def test_domain_changes_identity(domain,expected):
 assert audit({'mode':'identity','steps':'sqrt(x^2)=x','domain':domain})['status']==expected

@pytest.mark.parametrize('degree',[0,1,2,3,4])
def test_integral_reverse_limits_and_shrink(degree):
 for lo,hi in [('0','2'),('2','0'),('1','1')]:
  r=run({'task':'integral','expression':f'x^{degree}','mode':'definite','lower':lo,'upper':hi})
  assert r['status']=='ok',r
  from sympy import Rational
  assert Rational(r['result'])==Rational(int(hi)**(degree+1)-int(lo)**(degree+1),degree+1)

@pytest.mark.parametrize('side',[1,2,5,10])
def test_geometry_forward_inverse_and_shrink(side):
 for text,target,expected in [
  (f'Kwadrat ma bok {side} cm. Oblicz pole.','area',side*side),
  (f'Kwadrat ma bok {side} cm. Oblicz obwód.','perimeter',4*side),
  (f'Kwadrat ma pole {side*side} cm². Oblicz bok w cm.','a',side),
  (f'Kwadrat ma obwód {side*4} cm. Oblicz bok w cm.','a',side),
 ]:
  r=geometry({'text':text});assert r['status']=='solved',r
  assert next(row for row in r['results'] if row['target']==target)['solutions'][0]['exact']==str(expected),r

@pytest.mark.parametrize('text,truth',[
 ('Czy każda cięciwa okręgu jest średnicą?',False),
 ('Czy każda średnica okręgu jest cięciwą?',True),
 ('Czy każdy kwadrat jest prostokątem?',True),
 ('Czy każdy prostokąt jest kwadratem?',False),
])
def test_reverse_concept_relation(text,truth):
 r=answer(text);assert r['answers'][0]['truth'] is truth,r

@pytest.mark.parametrize('op,expected',[('AND','F'),('OR','T'),('XOR','T'),('IMPLIES','F'),('EQUIV','F')])
def test_logic_changed_operator(op,expected):
 assert run({'task':'logic','operator':op,'left':'T','right':'F','mode':'classical'})['result']==expected
