"""Backed-up withdrawal/reset of lesson bank and its derived reader."""
from pathlib import Path
from contextlib import closing
import hashlib,json,sqlite3,time,uuid,re

def action(request,book_path=None,memory_path=None,learning_directory=None):
 from learning_cases import LessonBook
 from durable_memory import DurableMemory
 from continuous_learning import Engine,BOOK,DEFAULT
 operation=request.get('action')
 backup_root=Path(book_path or BOOK).parent/'correction_backups'
 if operation=='lesson_backups':
  items=[]
  for path in sorted(backup_root.glob('*/manifest.json'),key=lambda p:p.stat().st_mtime,reverse=True)[:20]:
   manifest=json.loads(path.read_text(encoding='utf-8'));items.append({'id':path.parent.name,'created':manifest['created'],'operation':manifest['operation']})
  return {'backups':items}
 if operation not in ('lesson_withdraw','lesson_reset','lesson_restore'):raise ValueError('Nieznana operacja.')
 if request.get('confirmed') is not True:raise ValueError('Potwierdź wycofanie lub reset.')
 if operation=='lesson_reset' and request.get('confirmation')!='RESET':raise ValueError('Wpisz RESET, aby potwierdzić reset banku.')
 restore=None
 if operation=='lesson_restore':
  ident=request.get('backup_id','')
  if not isinstance(ident,str) or not re.fullmatch('[a-f0-9]{32}',ident):raise ValueError('Wybierz kopię z listy.')
  folder=backup_root/ident
  if not (folder/'manifest.json').is_file():raise ValueError('Nie ma takiej kopii zapasowej.')
  manifest=json.loads((folder/'manifest.json').read_text(encoding='utf-8'))
  for filename in ['lessons.sqlite','memory.sqlite','learning.sqlite']:
   path=folder/filename
   if path.stat().st_size>50_000_000 or hashlib.sha256(path.read_bytes()).hexdigest()!=manifest['files'].get(filename):raise ValueError('Kopia nie przeszła kontroli integralności.')
  restore={}
  for kind,table,condition in [('lessons','cases','1=1'),('memory','memory_entries',"namespace='correction'")]:
   with closing(sqlite3.connect((folder/(kind+'.sqlite')).resolve().as_uri()+'?mode=ro',uri=True)) as db:
    db.row_factory=sqlite3.Row
    if db.execute('PRAGMA integrity_check').fetchone()[0]!='ok':raise ValueError('Nieprawidłowa baza kopii.')
    restore[kind]=[dict(row) for row in db.execute(f'SELECT * FROM {table} WHERE {condition} LIMIT 5001')]
    if len(restore[kind])>5000:raise ValueError('Kopia przekracza limit wpisów.')
 book=LessonBook(book_path or BOOK);memory=DurableMemory(memory_path);engine=Engine(learning_directory or DEFAULT,book_path or BOOK)
 try:
  if operation=='lesson_withdraw':row=book.get(request.get('id'))
  connections=[engine.db,book.db,memory.db]
  for db in connections:db.execute('BEGIN IMMEDIATE')
  folder=Path(book_path or BOOK).parent/'correction_backups'/uuid.uuid4().hex;folder.mkdir(parents=True)
  manifest={'schema':'tsi.correction_backup/1','operation':operation,'created':time.time(),'files':{}}
  for name,source in [('lessons',Path(book_path or BOOK)),('memory',memory.path),('learning',engine.directory/'state.sqlite')]:
   target=folder/(name+'.sqlite')
   # Read-only connection sees the last committed snapshot while the reserved locks prevent writers.
   with closing(sqlite3.connect(source.resolve().as_uri()+'?mode=ro',uri=True,timeout=10)) as src,closing(sqlite3.connect(target)) as dst:src.backup(dst)
   manifest['files'][target.name]=hashlib.sha256(target.read_bytes()).hexdigest()
  (folder/'manifest.json').write_text(json.dumps(manifest,indent=2),encoding='utf-8')
  if operation=='lesson_withdraw':
   book.db.execute("UPDATE cases SET status='withdrawn' WHERE id=?",(row['id'],))
   from durable_memory import key
   memory.db.execute("UPDATE memory_entries SET status='retracted' WHERE namespace='correction' AND subject=?",(key(row['text']),))
   memory.db.execute('INSERT OR REPLACE INTO memory_meta VALUES(?,?)',('withdrawn_case:'+row['id'],'1'))
   memory.audit('lesson_withdrawn',case_id=row['id'],backup=folder.name)
  else:
   book.db.execute('DELETE FROM cases')
   memory.db.execute("DELETE FROM memory_entries WHERE namespace='correction'")
   if operation=='lesson_restore':
    for table,rows,db in [('cases',restore['lessons'],book.db),('memory_entries',restore['memory'],memory.db)]:
     for item in rows:
      columns=[v[1] for v in db.execute('PRAGMA table_info('+table+')')]
      if set(columns)!=set(item):raise ValueError('Kopia ma niezgodny format tabel.')
      db.execute('INSERT INTO '+table+' ('+','.join(columns)+') VALUES('+','.join('?' for _ in columns)+')',[item[k] for k in columns])
    memory.audit('correction_bank_restored',source_backup=request['backup_id'],backup=folder.name)
   else:memory.audit('correction_bank_reset',backup=folder.name)
  memory.db.execute("DELETE FROM memory_meta WHERE key='book_hash'")
  state=engine.state();state.update(enabled=False,active=None,previous=None,job=None)
  state['last']={'status':{'lesson_reset':'corrections_reset','lesson_restore':'corrections_restored','lesson_withdraw':'lesson_withdrawn'}[operation],'finished':time.time(),'reason':'Zmieniono bank poprawek; czytnik poprawek wyłączono i wstrzymano trening.','backup':folder.name}
  engine.save(state)
  book.db.commit();memory.db.commit();engine.db.commit()
  return {'status':{'lesson_reset':'reset','lesson_restore':'restored','lesson_withdraw':'withdrawn'}[operation],'backup_id':folder.name,'backup_files':manifest['files'],'training_paused':True,'derived_reader_disabled':True,'cases':book.list(),'weights_changed':False}
 except Exception:
  book.db.rollback();memory.db.rollback();engine.db.rollback()
  # Fail closed if a filesystem/commit failure happened after a partial change.
  with engine.db:
   state=engine.state();state.update(enabled=False,active=None,previous=None,job=None);engine.save(state)
  raise
 finally:book.close();memory.close();engine.close()
