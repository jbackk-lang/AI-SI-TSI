import pytest
from box_semantics import parse_box

@pytest.mark.parametrize('phrase,present', [('z przykrywką',True),('bez przykrywki',False),('dodaj przykrywkę',True),('uwzględnij przykrywkę',True),('nie uwzględniaj przykrywki',False),('nie pomijaj przykrywki',True)])
def test_cover_synonyms(phrase,present):
    r=parse_box(f'Oblicz powierzchnię pudełka 2x3x4 cm z dnem, {phrase}.')
    assert r['status']=='modeled',r
    assert r['frame']['faces']['top'] is present
    assert r['solutions'][0]['result']==('52' if present else '46')

@pytest.mark.parametrize('object',['pudełko','karton','skrzynia','pojemnik','prostopadłościan'])
@pytest.mark.parametrize('goal',['Oblicz objętość','Podaj kubaturę'])
def test_paraphrase_objects(object,goal):
    r=parse_box(f'{goal}. {object} ma wymiary 2 × 3 × 4 cm, bez dna.')
    assert r['status']=='modeled',r
    assert r['solutions'][0]['result']=='24'
    assert r['frame']['faces']['bottom'] is False

@pytest.mark.parametrize('phrase,value',[('z dnem',True),('bez dna',False),('bez denka',False),('z denkiem',True),('ze spodem',True),('bez spodu',False),('nie pomijaj dna',True),('nie pomiń dna',True),('nie uwzględniaj dna',False),('nie licz dna',False),('nie bez dna',True),('nie z dnem',False)])
def test_negation(phrase,value):
    r=parse_box(f'Pudełko 2x3x4 cm. Oblicz powierzchnię materiału, {phrase}, bez pokrywki.')
    assert r['status']=='modeled',r
    assert r['frame']['faces']['bottom'] is value
    assert r['solutions'][0]['result']==('46' if value else '40')

def test_revision_and_conflict():
    r=parse_box('Oblicz objętość pudełka 2x3x4 cm z denkiem — nie, bez denka.')
    assert r['status']=='modeled'
    assert r['frame']['faces']['bottom'] is False
    assert r['frame']['events'][-1]['supersedes']==0
    r=parse_box('Objętość pudełka 2x3x4 cm z dnem i bez dna.')
    assert r['status']=='needs_clarification'
    assert any('Sprzeczne' in issue['message'] for issue in r['frame']['issues'])

@pytest.mark.parametrize('phrase', ['bez dna i pokrywki','bez dna oraz wieczka','nie ma ani dna ani pokrywki'])
def test_coordination(phrase):
    r=parse_box(f'Pole powierzchni pudełka 2x3x4 cm, {phrase}.')
    assert r['status']=='modeled',r
    assert r['frame']['faces']['bottom'] is False and r['frame']['faces']['top'] is False

def test_named_mixed_units_and_reordering():
    r=parse_box('Pojemnik z dnem. Wysokość to 0,04 m, długość wynosi 2 cm, szerokość 30 mm. Podaj pojemność w mililitrach.')
    assert r['status']=='modeled',r
    assert r['solutions'][0]['result']=='24'
    assert r['unit']=='ml'

def test_goals_are_not_interchangeable():
    text='Pudełko bez dna i bez pokrywki 2x3x4 cm. '
    assert parse_box(text+'Oblicz objętość.')['status']=='modeled'
    assert parse_box(text+'Oblicz pojemność.')['status']=='needs_clarification'
    assert parse_box(text+'Oblicz powierzchnię.')['solutions'][0]['result']=='40'

def test_missing_parts_are_specific():
    r=parse_box('Pudełko ma wymiary 2x3x4 cm. Ile materiału potrzeba?')
    assert r['status']=='needs_clarification'
    assert {row['field'] for row in r['frame']['issues']}=={'bottom','top'}
    r=parse_box('Pudełko ma długość 2 cm. Policz objętość.')
    assert 'szerokość' in r['reason'] and 'wysokość' in r['reason']

@pytest.mark.parametrize('extra',['grubość 1 mm','4 otwory','dodatkowa długość 7 cm','bez jednej ściany'])
def test_no_silent_dropped_constraints(extra):
    r=parse_box(f'Objętość pudełka 2x3x4 cm. {extra}.')
    assert r['status']=='needs_clarification',r

def test_cube_and_closed():
    r=parse_box('Zamknięte pudełko: długość 2 cm, szerokość 3 cm, wysokość 4 cm. Powierzchnia materiału?')
    assert r['status']=='modeled',r
    assert r['solutions'][0]['result']=='52'
    r=parse_box('Sześcian o krawędzi 2 cm. Oblicz objętość w cm³.')
    assert r['status']=='modeled' and r['solutions'][0]['result']=='8',r

def test_other_families_untouched():
    assert parse_box('Dwie liczby mają sumę 13 i iloczyn 40.') is None
    assert parse_box('Z arkusza 20 cm na 30 cm wycina się kwadraty i zagina pudełko.') is None

@pytest.mark.parametrize('phrase,include',[('dodaj dno',True),('dolicz dno',True),('uwzględnij dno',True),('weź pod uwagę dno',True),('nie dodaj dna',False),('nie dodawaj dna',False),('nie doliczaj dna',False),('nie bierz pod uwagę dna',False),('dodaj dno, dodaj dno',True)])
def test_user_positive_and_inverse_requests(phrase,include):
    r=parse_box(f'Pudełko 2x3x4 cm, bez pokrywki. Oblicz powierzchnię. {phrase}.')
    assert r['status']=='modeled',r
    assert r['frame']['faces']['bottom'] is include
    assert r['solutions'][0]['result']==('46' if include else '40')
