import pytest
from geometry_measurements import polygon_measure,solve_named,number
from geometry_stories import run

def test_area_units_are_squared():
    r=polygon_measure({'points':[[0,0],[4,0],[4,3],[0,3]],'coordinate_unit':'cm','area_unit':'mm²','perimeter_unit':'mm'})
    assert r['area']['exact']=='1200' and r['perimeter']['exact']=='140' and r['verified']
    r=polygon_measure({'points':[[0,0],[4,0],[0,3]],'coordinate_unit':'m','area_unit':'ha','perimeter_unit':'cm'})
    assert r['area']['exact']=='3/5000' and r['perimeter']['exact']=='1200'

@pytest.mark.parametrize('kwargs',[{'coordinate_unit':'kg'},{'area_unit':'cm'},{'perimeter_unit':'m²'}])
def test_dimension_errors(kwargs):
    with pytest.raises(ValueError):polygon_measure({'points':[[0,0],[4,0],[0,3]],**kwargs})

@pytest.mark.parametrize('text,target,result,unit',[
('Oblicz pole prostokąta o bokach 2 cm i 3 cm.','area','6','cm²'),
('Prostokąt ma szerokość 30 cm i długość 2 m. Jaki jest obwód?','perimeter','23/5','m'),
('Podaj powierzchnię kwadratu o boku 4 cm.','area','16','cm²'),
('Kwadrat ma pole 25 cm². Oblicz bok w cm.','a','5','cm'),
('Pole prostokąta wynosi 12 cm², bok 3 cm. Oblicz szerokość.','b','4','cm'),
('Obwód prostokąta wynosi 14 cm, długość 4 cm. Oblicz szerokość.','b','3','cm'),
('Trójkąt: podstawa 6 cm, wysokość 4 cm. Podaj pole.','area','12','cm²'),
('Trójkąt ma boki 3 cm, 4 cm i 5 cm. Oblicz obwód.','perimeter','12','cm'),
('Koło ma promień 2 cm. Podaj pole.','area','4*pi','cm²'),
('Okrąg ma średnicę 4 cm. Oblicz długość okręgu.','perimeter','4*pi','cm'),
('Równoległobok ma podstawę 5 cm i wysokość 3 cm. Oblicz pole.','area','15','cm²'),
('Romb ma bok 5 cm i wysokość 3 cm. Oblicz pole.','area','15','cm²'),
('Trapez ma podstawy 3 cm i 5 cm, wysokość 2 cm. Oblicz pole.','area','8','cm²'),
('Nie obwód, tylko pole prostokąta o wymiarach 2 cm na 3 cm.','area','6','cm²'),
('Prostokąt: długość 2 centymetry, szerokość 3 centymetry. Oblicz pole w milimetrach kwadratowych.','area','600','mm²')])
def test_wording_units_and_inverse_tasks(text,target,result,unit):
    r=run({'text':text});assert r['status']=='solved',r
    row=next(item for item in r['results'] if item['target']==target)['solutions'][0]
    assert row['exact']==result and row['unit']==unit and row['verified'],r

def test_missing_height_is_explicit():
    r=run({'text':'Oblicz pole trójkąta o podstawie 6 cm.'})
    assert r['status']=='needs_clarification',r
    assert any(field['field']=='h' for issue in r['issues'] for field in issue.get('missing',[]))

def test_circle_is_not_disk():
    r=run({'text':'Oblicz pole okręgu o promieniu 2 cm.'})
    assert r['status']=='needs_clarification' and any('brzegiem' in issue['message'] for issue in r['frame']['issues'])

@pytest.mark.parametrize('text',[
'Oblicz pole prostokąta o bokach 2 cm i 3 cm z otworem.',
'Kwadrat ma bok 2 cm i 7. Oblicz pole.',
'Prostokąt ma bok 2 cm i bok 3 cm. Oblicz pole.',
'Oblicz pole kwadratu o boku 2 kg.',
'Kwadrat ma bok 2 cm. Oblicz pole w cm.'
])
def test_no_silent_dropped_condition_or_wrong_units(text):assert run({'text':text})['status']=='needs_clarification'

@pytest.mark.parametrize('shape,givens',[
('triangle',{'a':1,'b':2,'c':3}),
('rhombus',{'a':2,'h':3}),
('parallelogram',{'a':4,'b':2,'h':3}),
('trapezoid',{'a':2,'b':6,'c':1,'d':1}),
('triangle',{'a':3,'b':4,'c':5,'h':3})])
def test_impossible_geometry_is_not_just_a_formula(shape,givens):
    r=solve_named({'shape':shape,'targets':['area'],'givens':{k:{'value':v,'unit':'cm'} for k,v in givens.items()}})
    assert r['status']=='inconsistent',r

def test_height_is_relative_to_selected_base():
    r=solve_named({'shape':'triangle','targets':['area'],'givens':{k:{'value':v,'unit':'cm'} for k,v in {'a':3,'b':4,'c':5,'h':4}.items()},'output_units':{'area':'cm²'}})
    assert r['status']=='solved' and r['results'][0]['solutions'][0]['exact']=='6'

@pytest.mark.parametrize('value',['pi/0','sqrt(2)','__import__("os")','nan','2**999'])
def test_bounded_quantity_grammar(value):
    with pytest.raises(ValueError):number(value)
