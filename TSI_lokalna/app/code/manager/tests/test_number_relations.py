import itertools
import pytest
import sympy as s
from number_relations import formulate

RELATIONS={'sum':('sumę','13'),'difference':('różnicę','3'),'product':('iloczyn','40'),'ratio':('iloraz','8/5')}
@pytest.mark.parametrize('a,b',list(itertools.permutations(RELATIONS,2)))
def test_any_two_relations_in_any_order(a,b):
 left,v=RELATIONS[a];right,w=RELATIONS[b];r=formulate(f'Dwie liczby mają {left} {v} i {right} {w}.')
 assert r['status']=='modeled';assert {'x':'8','y':'5'} in r['solutions']
 assert {row['kind'] for row in r['relation_matrix']}=={a,b}
 assert all(set(row['residuals'])=={'0'} for row in r['substitution_checks'])

@pytest.mark.parametrize('text',[
 'Dwie liczby mają różnicę 13 i iloczyn 40.',
 'Różnica dwóch liczb wynosi 13, a ich iloczyn jest równy 40.',
 'Iloczyn dwóch liczb jest równy 40, a ich różnica wynosi 13. Oblicz liczby.'
])
def test_user_difference_product_variants(text):
 r=formulate(text);assert r['status']=='modeled';assert len(r['solutions'])==2
 for row in r['solutions']:
  x,y=s.sympify(row['x']),s.sympify(row['y']);assert s.simplify(x-y)==13;assert s.simplify(x*y)==40

@pytest.mark.parametrize('text',[
 'Dwie liczby mają iloraz 13 i różnicę 40.',
 'Iloraz dwóch liczb wynosi 13, a ich różnica wynosi 40.'
])
def test_ratio_difference(text):
 r=formulate(text);assert r['solutions']==[{'x':'130/3','y':'10/3'}]

def test_ratio_zero_checks_original_denominator():
 good=formulate('Dwie liczby mają sumę 10 i iloraz 0.');assert good['solutions']==[{'x':'0','y':'10'}]
 bad=formulate('Dwie liczby mają różnicę 0 i iloraz 0.');assert bad['status']=='inconsistent';assert not bad['solutions']

def test_dependent_and_contradictory_relations():
 assert formulate('Dwie liczby mają różnicę 0 i iloraz 1.')['status']=='needs_clarification'
 assert formulate('Dwie liczby mają różnicę 13 i iloraz 1.')['status']=='inconsistent'
 assert formulate('Dwie liczby mają sumę 13 i sumę 14.')['status']=='inconsistent'
 assert formulate('Dwie liczby mają sumę 13 i sumę 13.')['status']=='needs_clarification'

def test_third_relation_is_checked_not_ignored():
 assert formulate('Dwie liczby mają sumę 13 i różnicę 3 oraz iloczyn 40.')['status']=='modeled'
 assert formulate('Dwie liczby mają sumę 13 i różnicę 3 oraz iloczyn 41.')['status']=='inconsistent'

def test_integer_and_positive_domains():
 assert formulate('Dwie liczby całkowite mają różnicę 13 i iloczyn 40.')['status']=='inconsistent'
 r=formulate('Dwie dodatnie liczby mają różnicę 13 i iloczyn 40.');assert len(r['solutions'])==1
 assert formulate('Dwie liczby mają sumę 2 i iloczyn 5.')['status']=='inconsistent'

def test_atomic_ordered_comparisons_combine_with_other_relations():
 r=formulate('Dwie liczby mają iloczyn 40. Pierwsza jest o 3 większa od drugiej.');assert {'x':'8','y':'5'} in r['solutions']
 r=formulate('Dwie liczby mają różnicę 3. Pierwsza jest dwa razy tak duża jak druga.');assert r['solutions']==[{'x':'6','y':'3'}]

def test_consecutive_relation_composes_with_other_operations():
 r=formulate('Iloczyn dwóch kolejnych liczb całkowitych wynosi 12.');assert r['status']=='modeled'
 assert {'x':'4','y':'3'} in r['solutions']
 r=formulate('Iloraz dwóch kolejnych dodatnich liczb całkowitych wynosi 2.');assert r['solutions']==[{'x':'2','y':'1'}]

@pytest.mark.parametrize('text',[
 'Dwie liczby mają różnicę 13 i iloczyn.',
 'Dwie liczby mają sumę 13 i iloczyn 40 bez pokrywki.',
 'Dwie liczby mają sumę 13 i iloraz 1/0.',
 'Dwie liczby mają sumę 13 oraz nie iloczyn 40.',
 'Dwie liczby mają sumę 13 i iloczyn 40. Pomnóż wynik przez 2.'
])
def test_no_skipping_missing_values_negations_or_extra_conditions(text):
 assert formulate(text)['status']=='needs_clarification'

def test_non_numeric_tasks_are_not_stolen():
 assert formulate('pomnóż sumę 3 i 4 przez 2') is None
 assert formulate('Czy każda cięciwa jest średnicą?') is None
