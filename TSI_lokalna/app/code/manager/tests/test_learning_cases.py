import pytest
from learning_cases import LessonBook

@pytest.fixture
def book(tmp_path):
 b=LessonBook(tmp_path/'cases.sqlite');yield b;b.close()

def test_failure_is_not_automatically_a_label(book):
 r=book.add('Nieznany opis',diagnostic={'error':'brak roli'})
 assert r['status']=='pending';assert r['expected'] is None
 with pytest.raises(ValueError):book.assign(r['id'],'training')

def test_confirmed_reference_and_split(book):
 r=book.add('pomnóż sumę 3 i 4 przez 2','(3+4)*2','Poprawione nawiasy',True)
 assert r['status']=='confirmed';book.assign(r['id'],'holdout')
 assert len(book.export('holdout')['cases'])==1;assert not book.export('training')['cases']

def test_no_train_holdout_leak_or_duplicate(book):
 r=book.add('Moje zadanie','2+3','Potwierdzony cel',True);book.assign(r['id'],'training')
 duplicate=book.add('  MOJE   ZADANIE  ','2+3','Ten sam cel',True)
 assert duplicate['id']==r['id'];assert len(book.list())==1
 with pytest.raises(ValueError):book.assign(r['id'],'holdout')

def test_conflicting_corrections_not_silently_used(book):
 book.add('zadanie','2+3','Suma dwóch liczb',True)
 with pytest.raises(ValueError):book.add('zadanie','2*3','Iloczyn dwóch liczb',True)
 assert book.list()[0]['expected']=='(2 + 3)'

@pytest.mark.parametrize('expression',['1/0','2**999','(2+','__import__("os")'])
def test_invalid_reference_is_not_a_lesson(book,expression):
 with pytest.raises(ValueError):book.add('Treść',expression,'Poprawka wzoru',True)
 assert not book.list()

def test_unconfirmed_correction_rejected(book):
 with pytest.raises(ValueError):book.add('Treść','3+4','Poprawka wzoru',False)

def test_pending_error_can_be_confirmed_without_duplicate(book):
 r=book.add('Treść');s=book.add('Treść','3+4','Znaczenie poprawione',True)
 assert r['id']==s['id'];assert s['status']=='confirmed';assert len(book.list())==1
