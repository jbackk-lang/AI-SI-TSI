import json
from pathlib import Path
import pytest
import sympy as s
from semantic_reader import run
from semantic_source import Source,expression

CASES=json.loads(Path(__file__).with_name('semantic_reader_cases.json').read_text(encoding='utf-8'))
def source(ident):return next(c['input'] for c in CASES if c['id']==ident)

def test_original_fractional_classes():
    r=run(source('gimnazjum-2019-22'))
    assert r['verified'] and r['solutions']==[{'iiia':'24','iiib':'27'}],r
    assert not r['semantic_graph']['unrecognized']

@pytest.mark.parametrize('order,expected',[
 ('malejący',{'5/2'}),('rosnący',set()),('nierosnący',{'-2','5/2'}),('niemalejący',{'-2'}),('stały',{'-2'}),
])
def test_sequence_conditions_change_admissible_roots(order,expected):
    r=run(source('matura-2025-15').replace('malejący',order))
    assert {row['m'] for row in r['solutions']}==expected,r
    assert r['status']==('modeled' if expected else 'inconsistent')

def test_sequence_without_order_keeps_both_roots():
    r=run(source('matura-2025-15').replace(' i malejący',''))
    assert {row['m'] for row in r['solutions']}=={'-2','5/2'}

def test_trapezoid_angles():
    r=run(source('zpe-rownania-14'))
    assert r['verified'] and r['solutions']==[{'alpha':'10','beta':'170','gamma':'90','delta':'90'}],r

def test_opposite_angle_comparison_is_impossible():
    r=run(source('zpe-rownania-14').replace('mniejsza','większa'))
    assert r['status']=='inconsistent' and not r['solutions']

def test_changed_difference_and_changed_angle():
    r=run(source('zpe-rownania-14').replace('20°','40°'))
    assert r['solutions'][0]['alpha']=='20' and r['solutions'][0]['beta']=='160'
    r=run(source('zpe-rownania-14').replace('rozwartego','ostrego'))
    assert r['status']=='inconsistent'

@pytest.mark.parametrize('target,key,expected',[
 ('objętość','V','64*pi'),('wysokość','h','4'),('promień podstawy','r','4*sqrt(3)'),('pole powierzchni całkowitej','S','16*pi*(3 + 2*sqrt(3))'),
])
def test_cone_target_changes_formula(target,key,expected):
    r=run(source('matura-2025-25').replace('objętość',target))
    assert r['verified'],r
    assert s.simplify(s.sympify(r['solutions'][0][key])-s.sympify(expected))==0

def test_cone_scaling_uses_new_values():
    r=run(source('matura-2025-25').replace('długość 8','długość 16'))
    assert r['solutions'][0]['V']=='512*pi'

@pytest.mark.parametrize('angle',['0','180','240'])
def test_degenerate_cone_is_not_accepted(angle):
    r=run(source('matura-2025-25').replace('120°',angle+'°'))
    assert r['status']=='inconsistent' and not r['verified']

@pytest.mark.parametrize('id',['matura-2025-15','matura-2025-25','gimnazjum-2019-22','zpe-rownania-14'])
def test_unknown_condition_is_positioned_and_blocks_solving(id):
    text=source(id)+' Dodatkowo wynik musi być większy niż 999.'
    r=run(text)
    assert r['status']=='needs_clarification' and not r['verified']
    issues=r['semantic_graph']['unrecognized'];assert issues
    assert any('999' in text[i['start']:i['end']] for i in issues)
    for evidence in r['semantic_graph']['evidence']:assert text[evidence['start']:evidence['end']]==evidence['text']

def test_unknown_sequence_function_is_not_evaluated():
    text=source('matura-2025-15').replace('m^2+3','__import__(m)')
    r=run(text)
    assert r['status']=='needs_clarification'

def test_fractions_that_do_not_give_integer_counts_rejected():
    r=run(source('gimnazjum-2019-22').replace('33','34'))
    assert r['status']=='inconsistent'

def test_missing_relation_is_not_guessed():
    text=source('gimnazjum-2019-22')
    text=text.replace(' albo do wszystkich uczniów klasy IIIb dołączyć 1/4 uczniów klasy IIIa','')
    r=run(text)
    assert r['status']=='needs_clarification' and not r['verified']

def test_unknown_family_preserves_existing_pipeline():assert run('Dwie liczby mają sumę 20 i różnicę 4.') is None

def test_cuboid_function_domain_and_maximum():
    r=run(source('matura-2025-31'))
    assert r['verified'] and r['solutions'][0]['x']=='11/2',r
    assert r['functional_model']['expression']=='-2*x**2 + 22*x + 88'
    assert r['functional_model']['domain']=='Interval.open(0, 11)'
    assert r['optimization']['optimal_value']=='297/2'

def test_cuboid_minimum_is_not_an_unattained_infimum():
    r=run(source('matura-2025-31').replace('największe','najmniejsze'))
    assert r['status']=='no_optimum' and r['verified'],r
    assert not r['solutions'] and r['optimization']['optimal_value']=='88' and not r['optimization']['attained']

def test_cuboid_new_given_values():
    r=run(source('matura-2025-31').replace('długość 4','długość 6').replace('równa 15','równa 20'))
    assert r['solutions'][0]['x']=='7'

def test_cuboid_volume_objective_uses_different_formula():
    text=source('matura-2025-31').replace('pola powierzchni całkowitej','objętości').replace('pole powierzchni całkowitej','objętość').replace('największe','największa')
    r=run(text)
    assert r['solutions'][0]['x']=='11/2' and r['optimization']['optimal_value']=='121'

def test_different_function_variable_is_not_hardcoded():
    text=source('matura-2025-31').replace('(x)','(a)').replace(' x ',' a ')
    r=run(text)
    assert r['solutions'][0]['a']=='11/2',r

@pytest.mark.parametrize('edge',['AB','BD','ZZ'])
def test_cuboid_invalid_or_duplicate_edge_is_not_ignored(edge):
    text=source('matura-2025-31').replace('krawędź BC','krawędź '+edge)
    r=run(text)
    assert r['status']=='needs_clarification' and not r['verified']

def test_cuboid_inconsistent_lengths():
    r=run(source('matura-2025-31').replace('długość 4','długość 20'))
    assert r['status']=='inconsistent'

def test_unknown_cuboid_clause_keeps_source_offsets():
    r=run(source('matura-2025-31')+' Objętość dodatkowo wynosi 19.')
    assert r['status']=='needs_clarification' and r['semantic_graph']['unrecognized']

def test_unicode_offsets_and_powers():
    text=source('matura-2025-15').replace('m^2','m²')+' Żółty dodatkowy warunek.'
    r=run(text);assert r['status']=='needs_clarification'
    for item in r['semantic_graph']['unrecognized']:assert text[item['start']:item['end']]==item['text']
