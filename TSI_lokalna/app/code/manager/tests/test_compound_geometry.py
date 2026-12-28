import pytest
from geometry_stories import run

@pytest.mark.parametrize('text,target,expected,unit',[
 ('Oblicz obwód prostokąta o bokach podanej długości.\n5 cm i 7 cm','perimeter','24','cm'),
 ('Oblicz obwód prostokąta o bokach podanej długości.\n1 cm i 2 cm 4 mm','perimeter','34/5','cm'),
 ('Oblicz obwód prostokąta o bokach podanej długości.\n13 cm 2 mm i 11 cm 1 mm','perimeter','243/5','cm'),
 ('Oblicz obwód kwadratu o boku podanej długości.\n15 cm 2 mm','perimeter','304/5','cm'),
 ('Kwadrat o boku 18 dm 3 cm. Oblicz pole.','area','33489/100','dm²'),
 ('Prostokąt o bokach 5 cm i 2 dm. Oblicz obwód.','perimeter','1/2','m'),
])
def test_shared_quantities(text,target,expected,unit):
    r=run({'text':text})
    assert r['status']=='solved',r
    row=next(row for row in r['results'] if row['target']==target)['solutions'][0]
    assert row['verified'] and row['exact']==expected and row['unit']==unit

def test_incompatible_compound_units_rejected():
    r=run({'text':'Oblicz obwód kwadratu o boku 5 cm 2 kg.'})
    assert r['status']=='needs_clarification'

def test_extra_condition_remains_visible():
    r=run({'text':'Oblicz obwód prostokąta o bokach podanej długości. 5 cm i 7 cm. Jeden bok powiększ dwa razy.'})
    assert r['status']=='needs_clarification' and r['frame']['issues']
