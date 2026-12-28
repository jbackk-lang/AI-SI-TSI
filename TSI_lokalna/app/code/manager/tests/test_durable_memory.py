from pathlib import Path
import subprocess,sys,json,sqlite3
import pytest
from durable_memory import DurableMemory,recall
from learning_cases import LessonBook

def add(m,text='wylicz dodanie liczb 2 oraz 3',expr='2+3'):
 return m.remember_correction(text,expr,'Ręcznie potwierdzony sens działania.','test_user',True)
def test_survives_separate_python_process(tmp_path):
 p=tmp_path/'memory.sqlite'
 with DurableMemory(p) as m:add(m)
 code="import json,sys;sys.path.insert(0,sys.argv[1]);from durable_memory import DurableMemory;m=DurableMemory(sys.argv[2]);print(json.dumps(m.lookup_correction('wylicz dodanie liczb 2 oraz 3')));m.close()"
 module=Path(__import__('durable_memory').__file__).parent
 r=subprocess.run([sys.executable,'-X','utf8','-c',code,str(module),str(p)],capture_output=True,text=True,encoding='utf-8',check=True)
 assert json.loads(r.stdout)['calculation']['result']=='5'
def test_exact_matching_never_substitutes_numbers_or_negation(tmp_path):
 with DurableMemory(tmp_path/'m.sqlite') as m:
  add(m)
  assert m.lookup_correction('  WYLICZ dodanie liczb 2  oraz 3 ')['status']=='recalled'
  for text in ['wylicz dodanie liczb 2 oraz 4','nie wylicz dodanie liczb 2 oraz 3','wylicz odjęcie liczb 2 oraz 3','wylicz dodanie liczb 2 oraz 3 z wyjątkiem 2']:
   assert m.lookup_correction(text)['status']=='not_found'
def test_unconfirmed_error_does_not_become_fact(tmp_path):
 with DurableMemory(tmp_path/'m.sqlite') as m:
  m.record_failure('nieznane polecenie',{'guess':'2+3'})
  assert m.lookup_correction('nieznane polecenie')['status']=='not_found'
  assert m.rehearsal()==[]
  with pytest.raises(ValueError):m.remember_correction('tekst','2+3','powód','test',False)
def test_conflict_is_quarantined_and_resolution_keeps_history(tmp_path):
 with DurableMemory(tmp_path/'m.sqlite') as m:
  old=add(m);new=add(m,expr='2*3')
  assert m.lookup_correction('wylicz dodanie liczb 2 oraz 3')['status']=='conflict'
  assert not m.rehearsal()
  with pytest.raises(ValueError):m.resolve(old['id'],'wybór',False)
  m.resolve(old['id'],'Potwierdzam dodawanie, nie mnożenie.',True)
  assert m.lookup_correction('wylicz dodanie liczb 2 oraz 3')['calculation']['result']=='5'
  assert m.entry(new['id'])['status']=='retracted'
  assert len(m.rehearsal())==1
def test_holdout_and_pending_are_excluded(tmp_path):
 bank=tmp_path/'lessons.sqlite';book=LessonBook(bank)
 for split,text,expected in [('training','pierwszy tekst','2+3'),('holdout','sprawdzian tekst','7+9')]:
  row=book.add(text,expected,'Sprawdzona ręcznie poprawka.',True);book.assign(row['id'],split)
 book.add('pending tekst');book.close()
 with DurableMemory(tmp_path/'m.sqlite') as m:
  assert m.sync_book(bank)['imported']==1
  assert m.sync_book(bank)['unchanged']
  assert m.lookup_correction('pierwszy tekst')['status']=='recalled'
  assert m.lookup_correction('sprawdzian tekst')['status']=='not_found'
  assert m.lookup_correction('pending tekst')['status']=='not_found'
def test_backup_can_be_opened_independently(tmp_path):
 with DurableMemory(tmp_path/'m.sqlite') as m:
  add(m);saved=m.backup()
 with DurableMemory(tmp_path/'memory_backups'/saved['filename']) as copy:
  assert copy.lookup_correction('wylicz dodanie liczb 2 oraz 3')['calculation']['result']=='5'
def test_corrupt_payload_refused(tmp_path):
 with DurableMemory(tmp_path/'m.sqlite') as m:
  row=add(m)
  with m.db:m.db.execute('UPDATE memory_entries SET payload=? WHERE id=?',(json.dumps({'expression':'2*3'}),row['id']))
  assert m.lookup_correction('wylicz dodanie liczb 2 oraz 3')['status']=='integrity_error'
def test_dictionary_keeps_ambiguity_and_diacritics(tmp_path):
 p=tmp_path/'lexicon.json';p.write_text(json.dumps({'concepts':{'angle':{'forms':['kąt'],'meaning':'kąt geometryczny'},'person':{'forms':['kat'],'meaning':'inna nazwa'},'area':{'forms':['pole'],'meaning':'powierzchnia'},'field':{'forms':['pole'],'meaning':'pole fizyczne'}}}),encoding='utf-8')
 with DurableMemory(tmp_path/'m.sqlite') as m:
  m.sync_dictionary(p)
  assert m.meanings('kąt')[0]['candidates'][0]['concept']=='angle'
  assert m.meanings('kat')[0]['candidates'][0]['concept']=='person'
  assert m.meanings('pole')[0]['status']=='ambiguous'
def test_concurrent_duplicate_is_idempotent(tmp_path):
 path=tmp_path/'m.sqlite'
 with DurableMemory(path) as m:first=add(m)
 with DurableMemory(path) as m:assert add(m)['id']==first['id']
 with DurableMemory(path) as m:assert len(m.rehearsal())==1
