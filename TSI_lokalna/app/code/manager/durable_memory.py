"""Persistent supervised memory. Exact correction recall; ambiguous meanings retained.
Unconfirmed mistakes never become facts. Holdout corrections never enter recall/rehearsal.
"""
from pathlib import Path
from contextlib import contextmanager,closing
import hashlib,json,os,re,sqlite3,unicodedata,uuid
ROOT=Path(__file__).resolve().parents[2]
DEFAULT=Path(os.environ.get('TSI_MEMORY_PATH',str(ROOT/'runtime/tsi_memory.sqlite')))

def key(text):
 if not isinstance(text,str) or not 1<=len(text.strip())<=1500:raise ValueError('Podaj tekst o długości 1–1500 znaków.')
 return re.sub(r'\s+',' ',unicodedata.normalize('NFC',text).strip()).casefold()

def digest(payload):return hashlib.sha256(json.dumps(payload,ensure_ascii=False,sort_keys=True,separators=(',',':')).encode()).hexdigest()

class DurableMemory:
 def __init__(self,path=None):
  self.path=Path(path or DEFAULT);self.path.parent.mkdir(parents=True,exist_ok=True);self.db=sqlite3.connect(self.path,timeout=10);self.db.row_factory=sqlite3.Row;self.db.execute('PRAGMA journal_mode=WAL');self.db.execute('PRAGMA foreign_keys=ON')
  self.db.executescript('''CREATE TABLE IF NOT EXISTS memory_entries(id TEXT PRIMARY KEY,namespace TEXT NOT NULL,subject TEXT NOT NULL,payload TEXT NOT NULL,payload_hash TEXT NOT NULL,source TEXT NOT NULL,status TEXT NOT NULL,created TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,uses INTEGER NOT NULL DEFAULT 0,last_used TEXT,UNIQUE(namespace,subject,payload_hash));
CREATE INDEX IF NOT EXISTS memory_lookup ON memory_entries(namespace,subject,status);
CREATE TABLE IF NOT EXISTS memory_audit(id INTEGER PRIMARY KEY,event TEXT NOT NULL,entry_id TEXT,details TEXT NOT NULL,created TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP);
CREATE TABLE IF NOT EXISTS memory_meta(key TEXT PRIMARY KEY,value TEXT NOT NULL);''');self.db.commit()
 def close(self):self.db.close()
 def __enter__(self):return self
 def __exit__(self,*args):self.close()
 def audit(self,event,entry_id=None,**details):self.db.execute('INSERT INTO memory_audit(event,entry_id,details) VALUES(?,?,?)',(event,entry_id,json.dumps(details,ensure_ascii=False)))
 def _add(self,namespace,subject,payload,source,confirmed=False):
  subject=key(subject)
  if not isinstance(source,str) or not 1<=len(source)<=500:raise ValueError('Wymagane źródło wpisu.')
  encoded=json.dumps(payload,ensure_ascii=False,sort_keys=True);hashed=digest(payload);ident=digest([namespace,subject,hashed])[:32]
  with self.db:
   self.db.execute('BEGIN IMMEDIATE')
   old=self.db.execute('SELECT * FROM memory_entries WHERE id=?',(ident,)).fetchone()
   if old:return self.entry(ident)
   status='active' if confirmed is True else 'observed'
   if namespace=='correction' and confirmed is True:
    other=self.db.execute("SELECT id FROM memory_entries WHERE namespace=? AND subject=? AND status IN ('active','conflict')",(namespace,subject)).fetchall()
    if other:
     status='conflict';self.db.execute("UPDATE memory_entries SET status='conflict' WHERE namespace=? AND subject=? AND status='active'",(namespace,subject));self.audit('conflict_detected',ident,other_ids=[r['id'] for r in other])
   self.db.execute('INSERT INTO memory_entries(id,namespace,subject,payload,payload_hash,source,status) VALUES(?,?,?,?,?,?,?)',(ident,namespace,subject,encoded,hashed,source,status));self.audit('added',ident,namespace=namespace,status=status)
  return self.entry(ident)
 def entry(self,ident):
  row=self.db.execute('SELECT * FROM memory_entries WHERE id=?',(ident,)).fetchone()
  if row is None:raise ValueError('Nie ma takiego wpisu pamięci.')
  result=dict(row);result['payload']=json.loads(result['payload']);return result
 def remember_correction(self,text,expression,reason,source,confirmed=False):
  if confirmed is not True:raise ValueError('Poprawka wymaga jawnego potwierdzenia znaczenia.')
  if not isinstance(reason,str) or not 3<=len(reason.strip())<=1000:raise ValueError('Wyjaśnij poprawkę.')
  from semantic_matrix import expression_matrix,evaluate
  result=evaluate(expression_matrix(expression))
  if result['status']!='verified':raise ValueError('Poprawka musi mieć kompletne dane liczbowe.')
  return self._add('correction',text,dict(expression=result['expression']),source,True)
 def record_failure(self,text,diagnostic):
  if not isinstance(diagnostic,dict):raise ValueError('Diagnostyka musi być obiektem.')
  limited=json.loads(json.dumps(diagnostic,ensure_ascii=False)[:10000]) if len(json.dumps(diagnostic,ensure_ascii=False))<=10000 else {'message':'Diagnostyka przekroczyła limit.'}
  return self._add('mistake',text,limited,'local_observation',False)
 def lookup_correction(self,text):
  with self.db:
   self.db.execute("BEGIN IMMEDIATE")
   return self._lookup_correction(text)
 def _lookup_correction(self,text):
  subject=key(text);rows=self.db.execute("SELECT id,status FROM memory_entries WHERE namespace='correction' AND subject=? AND status IN ('active','conflict') ORDER BY created,id",(subject,)).fetchall()
  if not rows:return dict(status='not_found')
  if len(rows)!=1 or rows[0]['status']!='active':return dict(status='conflict',entry_ids=[r['id'] for r in rows],candidates=[dict(id=r['id'],expression=self.entry(r['id'])['payload']['expression'],source=self.entry(r['id'])['source']) for r in rows],message='Pamięć zawiera sprzeczne zatwierdzone interpretacje. Wskaż właściwą; żadnej nie użyto.')
  row=self.entry(rows[0]['id'])
  if digest(row['payload'])!=row['payload_hash'] or digest(['correction',row['subject'],row['payload_hash']])[:32]!=row['id']:return dict(status='integrity_error',message='Wpis pamięci nie przeszedł kontroli integralności.')
  from semantic_matrix import evaluate,expression_matrix
  try:calculation=evaluate(expression_matrix(row['payload']['expression']))
  except (ValueError,KeyError,TypeError):return dict(status='integrity_error',message='Zapisana interpretacja jest nieprawidłowa.')
  with self.db:self.db.execute('UPDATE memory_entries SET uses=uses+1,last_used=CURRENT_TIMESTAMP WHERE id=?',(row['id'],));self.audit('recalled',row['id'])
  return dict(status='recalled',entry_id=row['id'],source=row['source'],match='exact_normalized_text',calculation=calculation,scope='Zastosowano zatwierdzoną poprawkę i ponownie sprawdzono rachunek.')
 def resolve(self,ident,reason,confirmed=False):
  if confirmed is not True or not isinstance(reason,str) or len(reason.strip())<3:raise ValueError('Rozstrzygnięcie wymaga potwierdzenia i uzasadnienia.')
  entry=self.entry(ident)
  if entry['namespace']!='correction' or entry['status']!='conflict':raise ValueError('Wybierz sprzeczny wpis poprawki.')
  if digest(entry['payload'])!=entry['payload_hash']:raise ValueError('Wpis nie przeszedł kontroli integralności.')
  with self.db:
   self.db.execute("UPDATE memory_entries SET status='retracted' WHERE namespace='correction' AND subject=? AND id<>? AND status IN ('active','conflict')",(entry['subject'],ident));self.db.execute("UPDATE memory_entries SET status='active' WHERE id=?",(ident,));self.audit('conflict_resolved',ident,reason=reason.strip())
  return self.entry(ident)
 def sync_dictionary(self,path=None):
  from meaning_lexicon import PATH
  path=Path(path or PATH);data=json.loads(path.read_text(encoding='utf-8'));fingerprint=digest(data)
  old=self.db.execute("SELECT value FROM memory_meta WHERE key='dictionary_hash'").fetchone()
  if old and old[0]==fingerprint:return
  for concept,item in data['concepts'].items():
   for form in item['forms']:self._add('meaning',form,dict(concept=concept,meaning=item['meaning']),'approved_dictionary:'+concept,True)
  with self.db:self.db.execute("INSERT OR REPLACE INTO memory_meta VALUES('dictionary_hash',?)",(fingerprint,))
 def meanings(self,text):
  normalized=key(text);rows=self.db.execute("SELECT id,subject FROM memory_entries WHERE namespace='meaning' AND status='active' ORDER BY length(subject) DESC").fetchall();groups={}
  for row in rows:
   if re.search(r'(?<!\w)'+re.escape(row['subject'])+r'(?!\w)',normalized):
    entry=self.entry(row['id'])
    if digest(entry['payload'])==entry['payload_hash']:groups.setdefault(row['subject'],[]).append(dict(entry_id=row['id'],**entry['payload']))
  return [dict(form=form,status='known' if len(candidates)==1 else 'ambiguous',candidates=candidates) for form,candidates in groups.items()]
 def sync_book(self,path):
  path=Path(path)
  if not path.is_file():return dict(imported=0)
  with closing(sqlite3.connect(path.resolve().as_uri()+'?mode=ro',uri=True,timeout=5)) as book:
   book.row_factory=sqlite3.Row;rows=book.execute("SELECT id,text,expected,reason FROM cases WHERE status='confirmed' AND split='training' ORDER BY id LIMIT 2001").fetchall()
  if len(rows)>2000:raise ValueError('Przekroczono limit 2000 poprawek do synchronizacji.')
  fingerprint=digest([dict(r) for r in rows]);previous=self.db.execute("SELECT value FROM memory_meta WHERE key='book_hash'").fetchone()
  if previous and previous[0]==fingerprint:return dict(imported=len(rows),unchanged=True,holdout_included=False)
  valid={r['id']:r for r in rows}
  with self.db:
   for entry in self.db.execute("SELECT id,source,payload FROM memory_entries WHERE namespace='correction' AND source LIKE 'confirmed_training_case:%' AND status IN ('active','conflict')").fetchall():
    source_id=entry['source'].split(':',1)[1];source=valid.get(source_id)
    if source is None or json.loads(entry['payload'])['expression']!=source['expected']:
     self.db.execute("UPDATE memory_entries SET status='retracted' WHERE id=?",(entry['id'],));self.audit('source_lesson_withdrawn',entry['id'])
  for row in rows:
   entry=self.remember_correction(row['text'],row['expected'],row['reason'],'confirmed_training_case:'+row['id'],True)
   marker='withdrawn_case:'+row['id']
   if self.db.execute('SELECT 1 FROM memory_meta WHERE key=?',(marker,)).fetchone():
    with self.db:
     if entry['status']=='retracted' and digest(entry['payload'])==entry['payload_hash']:
      others=self.db.execute("SELECT id FROM memory_entries WHERE namespace='correction' AND subject=? AND id<>? AND status IN ('active','conflict')",(entry['subject'],entry['id'])).fetchall()
      state='conflict' if others else 'active'
      self.db.execute("UPDATE memory_entries SET status=? WHERE id=?",(state,entry['id']))
      if others:self.db.execute("UPDATE memory_entries SET status='conflict' WHERE namespace='correction' AND subject=? AND status='active'",(entry['subject'],))
      self.audit('lesson_reconfirmed',entry['id'])
     self.db.execute('DELETE FROM memory_meta WHERE key=?',(marker,))
  with self.db:self.db.execute("INSERT OR REPLACE INTO memory_meta VALUES('book_hash',?)",(fingerprint,))
  return dict(imported=len(rows),holdout_included=False)
 def rehearsal(self,limit=256):
  if type(limit) is not int or not 1<=limit<=2000:raise ValueError('Limit powtórek musi wynosić 1–2000.')
  rows=self.db.execute("SELECT id FROM memory_entries WHERE namespace='correction' AND status='active' ORDER BY uses ASC,COALESCE(last_used,'') ASC,id LIMIT ?",(limit,)).fetchall()
  entries=[self.entry(r['id']) for r in rows]
  return [dict(id=e['id'],text=e['subject'],expected=e['payload']['expression'],source=e['source']) for e in entries if digest(e['payload'])==e['payload_hash']]
 def stats(self):
  counts=[dict(r) for r in self.db.execute('SELECT namespace,status,COUNT(*) AS count FROM memory_entries GROUP BY namespace,status')]
  return dict(schema='tsi.durable_memory/1',counts=counts,audit_events=self.db.execute('SELECT COUNT(*) FROM memory_audit').fetchone()[0],persistent=True,holdout_used_for_recall=False,weights_changed=False)
 def backup(self):
  folder=self.path.parent/'memory_backups';folder.mkdir(exist_ok=True);target=folder/('tsi-memory-'+uuid.uuid4().hex+'.sqlite')
  with closing(sqlite3.connect(target)) as destination:self.db.backup(destination)
  with self.db:self.audit('backup_created',backup=target.name)
  return dict(status='saved',filename=target.name,sha256=hashlib.sha256(target.read_bytes()).hexdigest())

def recall(text,path=None,book=None):
 with DurableMemory(path) as memory:
  memory.sync_dictionary()
  if book is not None:memory.sync_book(book)
  return dict(correction=memory.lookup_correction(text),meanings=memory.meanings(text),memory=memory.stats())


def action(request,path=None,book=None):
 if book is None:
  from continuous_learning import BOOK
  book=BOOK
 with DurableMemory(path) as memory:
  memory.sync_dictionary();synced=memory.sync_book(book)
  operation=request.get('action')
  if operation=='memory_lookup':return dict(correction=memory.lookup_correction(request.get('text')),meanings=memory.meanings(request.get('text')),memory=memory.stats())
  if operation=='memory_resolve':memory.resolve(request.get('id'),request.get('reason'),request.get('confirmed') is True)
  if operation=='memory_backup':return memory.backup()
  return dict(memory=memory.stats(),synchronization=synced,rehearsal_examples=len(memory.rehearsal()))
