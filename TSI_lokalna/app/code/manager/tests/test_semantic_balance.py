import pytest
from semantic_balance import run

@pytest.mark.parametrize('p,q,d,word,expected',[
 (10,20,4,'mniejsze','40'),(10,20,4,'większe','-40'),
 (20,10,4,'większe','40'),(20,10,4,'mniejsze','-40'),
 (15,25,7,'mniejsze','70'),(12,20,6,'mniejsze','75'),
])
def test_percent_relation_direction(p,q,d,word,expected):
    r=run(f'Wiadomo, że {p}% pewnej liczby jest o {d} {word} od {q}% tej liczby. Wyznacz tę liczbę.')
    assert r['verified'] and r['solutions']==[{'x':expected}] and r['residuals']==['0']

def test_positive_domain_not_ignored():
    r=run('10% pewnej dodatniej liczby jest o 4 większe od 20% tej liczby. Oblicz tę liczbę.')
    assert r['status']=='inconsistent'

@pytest.mark.parametrize('p,q,d,status',[(10,10,4,'inconsistent'),(10,10,0,'needs_clarification')])
def test_equal_percentages(p,q,d,status):
    r=run(f'{p}% pewnej liczby jest o {d} mniejsze od {q}% tej liczby. Wyznacz tę liczbę.')
    assert r['status']==status

@pytest.mark.parametrize('before,after,verb,delta,expected',[
 (65,80,'dolano',12,'64'),(80,65,'odlano',12,'52'),
 (20,50,'dolano',9,'15'),(50,20,'odlano',9,'6'),
])
def test_volume_balance(before,after,verb,delta,expected):
    text=f'Do zbiornika wypełnionego w {before}% wodą {verb} {delta} litrów wody. Teraz woda wypełnia {after}% pojemności zbiornika. Ile litrów wody jest teraz w zbiorniku?'
    r=run(text)
    assert r['verified'] and r['solutions']==[{'now':expected}] and len(r['relation_matrix'])==3

@pytest.mark.parametrize('goal,target,expected',[
 ('Jaka jest pojemność zbiornika?','capacity','80'),
 ('Ile litrów wody było początkowo w zbiorniku?','initial','52'),
 ('Ile mililitrów wody jest teraz w zbiorniku?','now','64000'),
])
def test_goal_and_output_units(goal,target,expected):
    r=run('Do zbiornika wypełnionego w 65% wodą dolano 12 litrów wody. Teraz woda wypełnia 80% pojemności zbiornika. '+goal)
    assert r['solutions']==[{target:expected}]

def test_reversed_physical_change_is_inconsistent():
    r=run('Do zbiornika wypełnionego w 80% wodą dolano 12 litrów wody. Teraz woda wypełnia 65% pojemności zbiornika. Ile litrów wody jest teraz w zbiorniku?')
    assert r['status']=='inconsistent'

def allocation(total,spent,p,q,target='A',first='A',second='B'):
    return f'Przyznano {total} zł łącznie na projekty badawcze dla dwóch zespołów: A i B. Oba zespoły wykorzystały łącznie {spent} zł – zespół {first} wykorzystał {p}% przyznanych mu środków, a zespół {second} wykorzystał {q}% przyznanych mu środków. Oblicz kwotę przyznaną zespołowi {target}. Zapisz obliczenia.'

@pytest.mark.parametrize('total,spent,p,q,target,expected',[
 ('1 200 000','146700',13,11,'A','735000'),
 ('1200000','146700',13,11,'B','465000'),
 ('1000','150',10,20,'A','500'),
 ('1000','120',10,20,'B','200'),
])
def test_allocation_and_retargeting(total,spent,p,q,target,expected):
    r=run(allocation(total,spent,p,q,target))
    assert r['verified'] and r['solutions']==[{target.lower():expected}]

def test_swapping_actor_mentions_preserves_roles():
    r=run(allocation('1200000','146700',11,13,first='B',second='A'))
    assert r['solutions']==[{'a':'735000'}]

@pytest.mark.parametrize('text,status',[
 (allocation(1000,500,10,20),'inconsistent'),
 (allocation(1000,100,10,10),'needs_clarification'),
 (allocation(1000,200,10,10),'inconsistent'),
 (allocation(1000,150,10,20,first='A',second='A'),'needs_clarification'),
])
def test_ambiguous_and_impossible_allocations(text,status):assert run(text)['status']==status

@pytest.mark.parametrize('extra',[
 ' Pomiń drugi warunek.', ' Ale szukana liczba jest ujemna.',
 ' Dodatkowo liczba wynosi 12.', ' Oblicz też pole.',
])
def test_additional_conditions_not_dropped(extra):
    assert run('10% pewnej liczby jest o 4 mniejsze od 20% tej liczby. Wyznacz tę liczbę.'+extra) is None

def test_wrong_units_not_silently_converted():
    assert run('Do zbiornika wypełnionego w 65% wodą dolano 12 kg wody. Teraz woda wypełnia 80% pojemności zbiornika. Ile litrów wody jest teraz w zbiorniku?') is None

@pytest.mark.parametrize('tail,status,choices',[
 ('A. 52 litry B. 64 litry C. 77 litrów D. 80 litrów','modeled',['B']),
 ('A. 52 litry B. 63 litry C. 77 litrów D. 80 litrów','needs_clarification',[]),
 ('A. 52 litry B. 64 litry C. 64000 ml D. 80 litrów','needs_clarification',['B','C']),
])
def test_answers_are_checked_against_computed_quantity(tail,status,choices):
    r=run('Do zbiornika wypełnionego w 65% wodą dolano 12 litrów wody. Teraz woda wypełnia 80% pojemności zbiornika. Ile litrów wody jest teraz w zbiorniku? Wybierz właściwą odpowiedź spośród podanych. '+tail)
    assert r['status']==status and r['matching_options']==choices

def test_different_container_is_not_silently_equated():
    assert run('Do zbiornika wypełnionego w 65% wodą dolano 12 litrów wody. Teraz woda wypełnia 80% pojemności naczynia. Ile litrów wody jest teraz w zbiorniku?') is None
