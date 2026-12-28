import sys,json,sqlite3,threading,http.client,importlib.util
from pathlib import Path
import pytest
SOURCE=Path(__file__).resolve().parents[3]
sys.path.insert(0,str(SOURCE/'code/manager'))
from admin_auth import AdminAuth,protected
from correction_admin import action
from learning_cases import LessonBook
from durable_memory import DurableMemory
from continuous_learning import Engine

@pytest.fixture
def bank(tmp_path):
 book=tmp_path/'lessons.sqlite';memory=tmp_path/'memory.sqlite';learning=tmp_path/'learning'
 b=LessonBook(book);row=b.add('Pomnóż sumę 3 i 4 przez 2.','(3+4)*2','Potwierdzenie testowe',True);b.assign(row['id'],'training');b.close()
 with DurableMemory(memory) as m:m.sync_book(book)
 e=Engine(learning,book)
 with e.db:
  state=e.state();state.update(active={'id':'test-reader'},previous={'id':'previous'},job={'id':'in-flight'});e.save(state)
 e.close()
 return dict(book_path=book,memory_path=memory,learning_directory=learning),row

def test_withdraw_stops_recall_training_and_stale_promotion(bank):
 paths,row=bank;r=action({'action':'lesson_withdraw','id':row['id'],'confirmed':True},**paths)
 assert r['status']=='withdrawn' and r['cases'][0]['status']=='withdrawn'
 with DurableMemory(paths['memory_path']) as m:
  m.sync_book(paths['book_path']);assert m.lookup_correction(row['text'])['status']=='not_found';assert m.rehearsal()==[]
 e=Engine(paths['learning_directory'],paths['book_path'])
 assert not e.state()['enabled'] and e.state()['active'] is None and e.state()['previous'] is None
 assert e.snapshot()['training']==[]
 assert not e.finish('in-flight',{'status':'promoted'},{'id':'stale'})
 e.close()
 assert len(r['backup_files'])==3

def test_reset_and_restore(bank):
 paths,row=bank;r=action({'action':'lesson_reset','confirmed':True,'confirmation':'RESET'},**paths)
 assert r['cases']==[]
 with DurableMemory(paths['memory_path']) as m:
  m.sync_book(paths['book_path']);assert m.lookup_correction(row['text'])['status']=='not_found'
 restored=action({'action':'lesson_restore','backup_id':r['backup_id'],'confirmed':True},**paths)
 assert restored['status']=='restored' and restored['cases'][0]['expected']==row['expected']
 with DurableMemory(paths['memory_path']) as m:assert m.lookup_correction(row['text'])['status']=='recalled'
 e=Engine(paths['learning_directory'],paths['book_path']);assert e.state()['active'] is None and not e.state()['enabled'];e.close()

def test_reset_requires_confirmation(bank):
 paths,_=bank
 with pytest.raises(ValueError):action({'action':'lesson_reset','confirmed':True,'confirmation':'reset'},**paths)
 with pytest.raises(ValueError):action({'action':'lesson_reset','confirmation':'RESET'},**paths)
 b=LessonBook(paths['book_path']);assert len(b.list())==1;b.close()

def test_corrupt_backup_not_restored(bank):
 paths,_=bank;r=action({'action':'lesson_reset','confirmed':True,'confirmation':'RESET'},**paths)
 folder=paths['book_path'].parent/'correction_backups'/r['backup_id'];(folder/'lessons.sqlite').write_bytes(b'bad')
 with pytest.raises(ValueError):action({'action':'lesson_restore','confirmed':True,'backup_id':r['backup_id']},**paths)
 b=LessonBook(paths['book_path']);assert b.list()==[];b.close()

def test_reset_does_not_remove_dictionary_or_observations(bank):
 paths,_=bank
 with DurableMemory(paths['memory_path']) as m:
  m._add('meaning','bok',{'meaning':'część figury'},'test',True);m.record_failure('Przykład',{'status':'test'})
 action({'action':'lesson_reset','confirmation':'RESET','confirmed':True},**paths)
 with DurableMemory(paths['memory_path']) as m:assert m.meanings('bok') and any(x['namespace']=='mistake' for x in m.stats()['counts'])

def test_bad_lesson_can_be_replaced_after_withdraw(bank):
 paths,row=bank;action({'action':'lesson_withdraw','id':row['id'],'confirmed':True},**paths)
 b=LessonBook(paths['book_path']);r=b.add(row['text'],'3+4*2','Poprawiona interpretacja',True);assert r['status']=='confirmed' and r['split']=='training';b.close()
 with DurableMemory(paths['memory_path']) as m:m.sync_book(paths['book_path']);assert m.lookup_correction(row['text'])['calculation']['result']=='11'

def test_same_lesson_can_be_explicitly_reconfirmed(bank):
 paths,row=bank;action({'action':'lesson_withdraw','id':row['id'],'confirmed':True},**paths)
 b=LessonBook(paths['book_path']);b.add(row['text'],'(3+4)*2','Ponowne zatwierdzenie',True);b.close()
 with DurableMemory(paths['memory_path']) as m:m.sync_book(paths['book_path']);assert m.lookup_correction(row['text'])['calculation']['result']=='14'

def test_password_protects_word_teaching():
 assert protected('/api/vocabulary',{'action':'teach'})
 assert not protected('/api/vocabulary',{'action':'explain'})

def test_setup_login_logout_timeout_and_no_plaintext(tmp_path):
 now=[0.];auth=AdminAuth(tmp_path/'auth.json',clock=lambda:now[0]);cookie=auth.login('Test-password-123!',setup=True)
 assert auth.authenticated(cookie)
 assert 'Test-password-123!' not in auth.path.read_text()
 with pytest.raises(ValueError):auth.login('Test-password-123!',setup=True)
 auth.logout(cookie);assert not auth.authenticated(cookie)
 with pytest.raises(ValueError):auth.login('Wrong-password-123')
 cookie=auth.login('Test-password-123!');assert auth.authenticated(cookie);now[0]=1801;assert not auth.authenticated(cookie)
 assert not auth.authenticated('broken cookie')

def test_rate_limit_and_restart_invalidates_sessions(tmp_path):
 auth=AdminAuth(tmp_path/'auth.json');cookie=auth.login('Test-password-123!',setup=True)
 assert not AdminAuth(auth.path).authenticated(cookie)
 for _ in range(5):
  with pytest.raises(ValueError):auth.login('Wrong-password-123')
 with pytest.raises(ValueError,match='Zbyt wiele'):auth.login('Test-password-123!')

def test_api_gate(tmp_path):
 spec=importlib.util.spec_from_file_location('admin_test_server',SOURCE/'dashboard_server.py');mod=importlib.util.module_from_spec(spec);spec.loader.exec_module(mod)
 mod.ADMIN_AUTH=AdminAuth(tmp_path/'http-auth.json');mod.foundations=lambda data:{'status':'allowed'}
 server=mod.LocalServer(('127.0.0.1',0),mod.Handler);port=server.server_port;thread=threading.Thread(target=server.serve_forever,daemon=True);thread.start()
 def request(path,data=None,cookie=None,origin=True):
  c=http.client.HTTPConnection('127.0.0.1',port,timeout=10);headers={'Content-Type':'application/json'}
  if origin:headers['Origin']='http://127.0.0.1:'+str(port)
  if cookie:headers['Cookie']=cookie.split(';')[0]
  c.request('POST' if data is not None else 'GET',path,json.dumps(data) if data is not None else None,headers);r=c.getresponse();status=r.status;cookies=r.getheader('Set-Cookie');body=r.read().decode();c.close();return status,cookies,body
 try:
  assert 'Ustaw hasło' in request('/lekcje')[2]
  for name in ['lesson_list','lesson_reset','lesson_withdraw','lesson_restore','memory_lookup','memory_resolve','learning_toggle']:
   assert request('/api/foundations',{'action':name})[0]==401
  assert request('/api/foundations',{'action':'geometry_measure'})[0]==200
  assert request('/api/admin/setup',{'password':'Test-password-123!'},origin=False)[0]==403
  status,cookie,_=request('/api/admin/setup',{'password':'Test-password-123!'})
  assert status==200 and 'HttpOnly' in cookie and 'SameSite=Strict' in cookie
  assert request('/api/foundations',{'action':'lesson_list'},cookie)[0]==200
  assert 'lesson-form' in request('/lekcje',cookie=cookie)[2]
  assert request('/api/admin/logout',{},cookie)[0]==200
  assert request('/api/foundations',{'action':'lesson_list'},cookie)[0]==401
 finally:server.shutdown();server.server_close();thread.join()
