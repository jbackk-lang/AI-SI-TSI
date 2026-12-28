"""Local records and conversations; retrieval never changes evidence status."""
import sqlite3,json,hashlib,datetime,re
from pathlib import Path
from contextlib import closing

def now():return datetime.datetime.now(datetime.timezone.utc).isoformat()

class Store:
 def __init__(self,path):
  self.path=Path(path);self.path.parent.mkdir(parents=True,exist_ok=True)
  with closing(self.connect()) as c,c:
   c.executescript('''CREATE TABLE IF NOT EXISTS records(id TEXT PRIMARY KEY,kind TEXT,title TEXT,body TEXT,metadata TEXT,created TEXT);
   CREATE VIRTUAL TABLE IF NOT EXISTS search_index USING fts5(id UNINDEXED,title,body,tokenize='unicode61 remove_diacritics 2');
   CREATE TABLE IF NOT EXISTS messages(id INTEGER PRIMARY KEY,created TEXT,session TEXT,request TEXT,response TEXT);
   CREATE TABLE IF NOT EXISTS context(session TEXT PRIMARY KEY,facts TEXT);''')
 def connect(self):return sqlite3.connect(self.path,timeout=10)
 def add(self,kind,title,body,metadata=None):
  metadata=metadata or {};key=hashlib.sha256(json.dumps([kind,title,body,metadata],sort_keys=True,ensure_ascii=False).encode()).hexdigest()
  with closing(self.connect()) as c,c:
   cursor=c.execute('INSERT OR IGNORE INTO records VALUES(?,?,?,?,?,?)',(key,kind,title,body,json.dumps(metadata,ensure_ascii=False),now()))
   if cursor.rowcount:c.execute('INSERT INTO search_index VALUES(?,?,?)',(key,title,body))
  return key
 def search(self,query,limit=8):
  terms=re.findall(r'[^\W_]+',query,re.UNICODE)[:16]
  if not terms:return []
  match=' OR '.join('"'+v+'"' for v in terms)
  with closing(self.connect()) as c:
   rows=c.execute('SELECT r.id,r.kind,r.title,r.body,r.metadata,r.created FROM search_index s JOIN records r ON r.id=s.id WHERE search_index MATCH ? ORDER BY bm25(search_index) LIMIT ?',(match,max(1,min(int(limit),20)))).fetchall()
  return [dict(zip(('id','kind','title','body','metadata','created'),(a,b,d,e,json.loads(f),g))) for a,b,d,e,f,g in rows]
 def log(self,session,request,response):
  with closing(self.connect()) as c,c:c.execute('INSERT INTO messages(created,session,request,response) VALUES(?,?,?,?)',(now(),session,json.dumps(request,ensure_ascii=False),json.dumps(response,ensure_ascii=False)))
 def history(self,session):
  with closing(self.connect()) as c:rows=c.execute('SELECT created,request,response FROM messages WHERE session=? ORDER BY id DESC LIMIT 60',(session,)).fetchall()
  return [dict(created=a,request=json.loads(b),response=json.loads(d)) for a,b,d in reversed(rows)]
 def facts(self,session,value=None):
  with closing(self.connect()) as c,c:
   if value is not None:c.execute('INSERT OR REPLACE INTO context VALUES(?,?)',(session,json.dumps(value)));return value
   row=c.execute('SELECT facts FROM context WHERE session=?',(session,)).fetchone();return json.loads(row[0]) if row else []
 def counts(self):
  with closing(self.connect()) as c:return dict(c.execute('SELECT kind,count(*) FROM records GROUP BY kind').fetchall())

 def state(self,session,key,value=None):
  with closing(self.connect()) as c,c:
   c.execute('CREATE TABLE IF NOT EXISTS skill_state(session TEXT,key TEXT,value TEXT,PRIMARY KEY(session,key))')
   if value is not None:c.execute('INSERT OR REPLACE INTO skill_state VALUES(?,?,?)',(session,key,json.dumps(value,ensure_ascii=False)));return value
   row=c.execute('SELECT value FROM skill_state WHERE session=? AND key=?',(session,key)).fetchone();return json.loads(row[0]) if row else None
