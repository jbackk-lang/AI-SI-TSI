import pytest,json
from pathlib import Path
import sympy as s
from trigonometry import run
from trig_reader import classify

@pytest.mark.parametrize('angle,unit,sin,cos,tan',[(30,'deg','1/2','sqrt(3)/2','sqrt(3)/3'),(45,'deg','sqrt(2)/2','sqrt(2)/2','1'),(60,'deg','sqrt(3)/2','1/2','sqrt(3)'),('pi/6','rad','1/2','sqrt(3)/2','sqrt(3)/3'),(50,'gon','sqrt(2)/2','sqrt(2)/2','1')])
def test_exact_angles_and_units(angle,unit,sin,cos,tan):
    r=run({'mode':'functions','angle':angle,'angle_unit':unit});assert r['verified']
    for key,expected in [('sin',sin),('cos',cos),('tan',tan)]:assert s.simplify(s.sympify(r['functions'][key]['exact'])-s.sympify(expected))==0

def test_undefined_is_not_a_number():
    r=run({'mode':'functions','angle':90});assert r['functions']['tan']['defined'] is False
    assert r['functions']['cot']['exact']=='0'
    r=run({'mode':'functions','angle':0});assert r['functions']['cot']['defined'] is False
    assert r['functions']['tan']['exact']=='0'

def test_mixed_units_and_reference_angle():
    legs={'opposite':{'value':3,'unit':'cm'},'adjacent':{'value':'0.04','unit':'m'}}
    r=run({'mode':'legs','legs':legs,'output_unit':'cm'});assert r['sides']['hypotenuse']['exact']=='5' and r['functions']['sin']['exact']=='3/5' and r['verified']
    r2=run({'mode':'legs','legs':{'opposite':legs['adjacent'],'adjacent':legs['opposite']},'output_unit':'cm'})
    assert r2['sides']['hypotenuse']['exact']=='5' and r2['functions']['sin']['exact']=='4/5' and r2['functions']['tan']['exact']=='4/3'

@pytest.mark.parametrize('role,value,angle',[('hypotenuse',10,30),('opposite',5,30),('adjacent',5,60)])
def test_angle_and_one_side(role,value,angle):
    r=run({'mode':'angle_side','angle':angle,'known_role':role,'known_value':value,'known_unit':'cm','output_unit':'cm'})
    assert r['sides']['hypotenuse']['exact']=='10' and r['verified']

@pytest.mark.parametrize('sample',[
{'mode':'functions','angle':91},{'mode':'functions','angle':-1},
{'mode':'angle_side','angle':90,'known_role':'hypotenuse','known_value':2,'known_unit':'cm'},
{'mode':'angle_side','angle':0,'known_role':'hypotenuse','known_value':2,'known_unit':'cm'},
{'mode':'legs','legs':{'opposite':{'value':-1,'unit':'cm'},'adjacent':{'value':2,'unit':'cm'}}},
{'mode':'legs','legs':{'opposite':{'value':1,'unit':'kg'},'adjacent':{'value':2,'unit':'cm'}}}])
def test_invalid_or_degenerate_data(sample):
    with pytest.raises(ValueError):run(sample)

@pytest.mark.parametrize('text,expected',[
('Jest bokiem trójkąta prostokątnego. Leży naprzeciw kąta prostego.','hypotenuse'),
('W liczniku jest przyprostokątna naprzeciw wybranego kąta. Mianownikiem jest przeciwprostokątna.','sin'),
('W liczniku jest przyprostokątna przy wybranym kącie. Mianownikiem jest przeciwprostokątna.','cos'),
('W liczniku jest przyprostokątna naprzeciw wybranego kąta. Mianownikiem jest przyprostokątna przy kącie.','tan'),
('W liczniku jest przyprostokątna przy wybranym kącie. Mianownikiem jest przyprostokątna naprzeciw kąta.','cot')])
def test_neural_gate_for_ratio_meanings(text,expected):
    import trig_reader
    manifest=json.loads((Path(trig_reader.__file__).parent/'trig_artifacts/manifest.json').read_text())
    r=classify(text)
    if manifest['qualified']:assert r['status']=='recognized' and r['concept']==expected
    else:assert r['status']=='not_qualified'
