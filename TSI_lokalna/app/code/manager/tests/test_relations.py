import pytest
import sympy as s
from physical_units import parse_unit,convert,UnitError
from relations import solve_relation,MODELS

@pytest.mark.parametrize('a,b,factor',[('centymetr','m',s.Rational(1,100)),('km/h','m/s',s.Rational(5,18)),('kg/m³','g/cm³',s.Rational(1,1000)),('N*m','J',1),('kWh','J',3600000),('MPa','Pa',10**6),('µA','A',s.Rational(1,10**6)),('mW','MW',s.Rational(1,10**9)),('Qg','kg',10**27),('qm','m',s.Rational(1,10**30)),('kg m^-3','kg/m³',1),('m2','m²',1)])
def test_units(a,b,factor):
    x,y=parse_unit(a),parse_unit(b)
    assert x.dimensions==y.dimensions
    assert x.factor/y.factor==factor

@pytest.mark.parametrize('text',['__import__("os")','m^100','m+kg','°C/m','m/0','m//s','kg;print(1)'])
def test_invalid(text):
    with pytest.raises(UnitError):parse_unit(text)

def test_temperature():
    assert convert({'value':'32','from_unit':'°F','to_unit':'°C'})['solutions'][0]['exact']=='0'
    assert convert({'value':'-274','from_unit':'°C','to_unit':'K'})['status']=='invalid_input'

def test_unknown_precise():
    r=convert({'value':'2','from_unit':'msz','to_unit':'m/s'})
    assert r['issues'][0]['input']=='msz' and r['issues'][0]['field']=='from_unit'
    assert 'msz' in r['issues'][0]['message']
    assert convert({'value':'2','from_unit':'kg','to_unit':'m'})['status']=='invalid_input'

TARGETS={'molar_mass':('amount','mol','1'),'concentration':('concentration','mol/l','1/5'),'dilution':('c2','mol/l','2/5'),'molality':('molality','mol/kg','1/5'),'purchase':('price','PLN','12'),'containers':('each','l','5/2'),'tiles':('total','m²','5'),'rectangle':('b','cm','6'),'rectangle_difference':('b','cm','6'),'triangle':('area','cm²','20'),'circle':('area','cm²','100*pi'),'box':('c','cm','40'),'cube':('a','cm','20'),'cylinder':('volume','l','2*pi'),'motion':('speed','km/h','60'),'density':('mass','kg','2'),'flow':('time','min','12'),'sum':('b','kg','3/2'),'ratio':('a','l','20'),'discount':('after','PLN','170')}
@pytest.mark.parametrize('model',list(MODELS))
def test_model_examples(model):
    target,unit,expected=TARGETS[model]
    r=solve_relation({'model':model,'target':target,'output_unit':unit,'quantity_kind':'volume' if model=='ratio' else 'mass','givens':{key:{'value':v[0],'unit':v[1]} for key,v in MODELS[model]['defaults'].items()}})
    assert r['status']=='solved',r
    assert s.simplify(s.sympify(r['solutions'][0]['exact'])-s.sympify(expected))==0

def test_missing_and_domains():
    r=solve_relation({'model':'motion','target':'speed','output_unit':'m/s','givens':{}})
    assert r['status']=='needs_input',r
    assert {v['field'] for v in r['missing']}=={'distance','time'}
    r=solve_relation({'model':'containers','target':'n','output_unit':'szt.','givens':{'each':{'value':'2','unit':'l'},'total':{'value':'5','unit':'l'}}})
    assert r['status']=='inconsistent'

def test_unknown_field_and_name():
    r=solve_relation({'model':'motion','target':'time','output_unit':'s','givens':{'speed':{'value':'2','unit':'msz'}}})
    assert r['issues'][0]['input']=='msz' and r['issues'][0]['value']=='2' and r['issues'][0]['label']=='Prędkość'

def test_solution_branches_and_jacobian():
    r=solve_relation({'model':'rectangle','target':'a','output_unit':'m','givens':{'area':{'value':'48','unit':'m²'},'perimeter':{'value':'28','unit':'m'}}})
    assert r['status']=='ambiguous'
    assert len(r['solution_matrix']['rows'])==2
    assert {row[0] for row in r['solution_matrix']['rows']}=={'6','8'}
    assert r['matrix']['type']=='nonlinear'
    assert r['matrix']['jacobian'][0]==['-b','-a','1','0']

def test_linear_and_inconsistent():
    r=solve_relation({'model':'sum','target':'b','output_unit':'kg','givens':{'a':{'value':'2','unit':'kg'},'total':{'value':'3500','unit':'g'}}})
    assert r['matrix']['type']=='linear'
    assert r['matrix']['A']==[['-1','-1','1']]
    r=solve_relation({'model':'rectangle','target':'perimeter','output_unit':'m','givens':{'a':{'value':'2','unit':'m'},'b':{'value':'3','unit':'m'},'area':{'value':'7','unit':'m²'}}})
    assert r['status']=='inconsistent'

@pytest.mark.parametrize('a,b,value',[('mmol','mol',s.Rational(1,1000)),('mol/l','mol/m³',1000),('g/mol','kg/mol',s.Rational(1,1000)),('M','mol/l',1),('ppm','%',s.Rational(1,10000)),('ppb','ppm',s.Rational(1,1000))])
def test_chemical_units(a,b,value):
    x,y=parse_unit(a),parse_unit(b)
    assert x.dimensions==y.dimensions and x.factor/y.factor==value

def test_chemical_incompatible():
    assert convert({'value':'1','from_unit':'mol/l','to_unit':'g/l'})['status']=='invalid_input'
    assert convert({'value':'1','from_unit':'ppm','to_unit':'mg/l'})['status']=='invalid_input'

def test_dilution_does_not_concentrate():
    r=solve_relation({'model':'dilution','target':'c2','output_unit':'mol/l','givens':{'c1':{'value':'1','unit':'mol/l'},'v1':{'value':'2','unit':'l'},'v2':{'value':'1','unit':'l'}}})
    assert r['status']=='inconsistent'


def test_chemical_fraction_meaning():
    assert convert({'value':'1','from_unit':'g/kg','to_unit':'ml/l'})['status']=='invalid_input'
    assert convert({'value':'1','from_unit':'ppm','to_unit':'mg/kg'})['issues'][0]['field']=='relative_basis'
    assert convert({'value':'1','from_unit':'ppm','to_unit':'mg/kg','relative_basis':'mass'})['solutions'][0]['exact']=='1'
    assert convert({'value':'1','from_unit':'g/kg','to_unit':'ppm'})['solutions'][0]['exact']=='1000'
    assert convert({'value':'1','from_unit':'rad','to_unit':'%'})['status']=='invalid_input'
    assert parse_unit('mol dm−3').factor==1000
