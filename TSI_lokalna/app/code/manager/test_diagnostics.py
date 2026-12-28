import pytest
from input_validation import validate,InputError

@pytest.mark.parametrize('text,start,fragment',[
 ('2*(x+3',2,'Brakuje'),('x + * 2',4,'Nieprawidłowy'),('sin()',0,'argumentu'),
 ('x+2)',3,'Nadmiarowy'),('(x+2]',4,'nie pasuje'),('sqrt(x',4,'Brakuje'),
 ('x² + * 2',5,'Nieprawidłowy'),('x =',3,'strony'),('x==2',1,'równości'),
])
def test_locations(text,start,fragment):
 with pytest.raises(InputError) as caught:validate({'task':'workspace','expression':text})
 d=caught.value.diagnostic;assert d['start']==start and fragment in d['message'] and d['hint']

@pytest.mark.parametrize('text',['x² − 64','2*(x+3)','sin(x)','x^2=9','sqrt(x)+pi','x/2','exp(-x)','(x+1)**2'])
def test_valid(text):assert validate({'task':'workspace','expression':text})['valid']

def test_matrix_row():
 with pytest.raises(InputError) as caught:validate({'task':'matrix','operation':'det','a':'[[1,2],[3,4,5]]'})
 d=caught.value.diagnostic;assert d['field']=='a' and d['start']==7 and 'Wiersz 2' in d['message']

@pytest.mark.parametrize('a,b,op',[('[[1,2]]','[[1,2]]','multiply'),('[[1,2],[3,4]]','[[1,2]]','add'),('[[1,2],[3,4]]','[[1,2]]','solve')])
def test_dimensions(a,b,op):
 with pytest.raises(InputError) as caught:validate({'task':'matrix','operation':op,'a':a,'b':b})
 assert caught.value.diagnostic['field']=='b'

@pytest.mark.parametrize('text',['[[1,]]','[[1,"x"]]','[["1/0"]]','[]'])
def test_bad_matrix(text):
 with pytest.raises(InputError):validate({'task':'matrix','operation':'det','a':text})

def test_integral_plot_values():
 from academic import run
 r=run({'task':'integral','expression':'x^2'})
 assert len(r['plot']['curves'])==2
 for curve,expected in zip(r['plot']['curves'],[4,8/3]):
  point=next(p for p in curve['points'] if abs(p['x']-2)<1e-9)
  assert point['y']==pytest.approx(expected)

def test_definite_plot_bounds():
 from academic import run
 r=run({'task':'integral','expression':'x^2','mode':'definite','lower':'3','upper':'0'})
 assert r['result']=='-9' and r['plot']['bounds']==['3','0']
 assert r['plot']['curves'][0]['points'][0]['x']==0

def test_integral_plot_gap():
 from academic import run
 r=run({'task':'integral','expression':'1/x'})
 assert next(p for p in r['plot']['curves'][0]['points'] if p['x']==0)['y'] is None
