import pytest
from ratio_semantics import parse_ratio

@pytest.mark.parametrize('text,expected',[
 ('Licznik to bok przeciwległy do kąta. Mianownik to przeciwprostokątna.',[(0,0),(1,2)]),
 ('Licznik to bok przyległy do kąta. Mianownik to przeciwprostokątna.',[(0,1),(1,2)]),
 ('Dzielimy bok naprzeciw kąta przez bok przy kącie.',[(0,0),(1,1)]),
 ('Dzielimy bok przy kącie przez bok naprzeciw kąta.',[(0,1),(1,0)]),
 ('Podziel przyprostokątną przeciwległą do wybranego kąta przez przeciwprostokątną.',[(0,0),(1,2)]),
 ('Mianownikiem ułamka jest bok naprzeciw kąta prostego. Licznikiem ułamka jest bok przy wybranym kącie.',[(1,2),(0,1)]),
 ('W liczniku jest bok naprzeciw wybranego kąta. Na dole ilorazu jest bok przyległy do wybranego kąta.',[(0,0),(1,1)]),
 ('Jako licznik wybieramy przyprostokątna przy kącie. Jako mianownik występuje przyprostokątna naprzeciw kąta.',[(0,1),(1,0)])])
def test_explicit_new_aliases_and_composition(text,expected):
 parts=parse_ratio(text);assert [(p['role'],p['side']) for p in parts]==expected
 assert all(p['canonical'] and p['text'] for p in parts)

@pytest.mark.parametrize('text',[
 'Licznik to nie bok naprzeciw kąta. Mianownik to przeciwprostokątna.',
 'Licznik to bok naprzeciw kąta przy kącie. Mianownik to przeciwprostokątna.',
 'Licznik to bok naprzeciw kąta. Licznik to przeciwprostokątna.',
 'Licznik to bok naprzeciw kąta. Mianownik to przeciwprostokątna bez dna.',
 'Dzielimy bok naprzeciw kąta przez bok przy kącie albo przeciwprostokątną.',
 'Dzielimy bok przez bok.', 'Dzielimy przez przeciwprostokątną.',
 'Nie dzielimy bok przy kącie przez bok naprzeciw kąta.',
 'Licznik mianownik to bok przy kącie. Mianownik to przeciwprostokątna.',
 'Licznik to bok przy kącie. Mianownik to przeciwprostokątna. Dodatkowy warunek.'
])
def test_full_input_consumption_and_no_guessing(text):
 with pytest.raises(ValueError):parse_ratio(text)
