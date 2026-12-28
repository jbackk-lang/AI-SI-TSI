"""Profile/topic-scoped new-word shelf with traceable dictionary consultation."""
from pathlib import Path
from contextlib import closing
import copy,datetime,hashlib,json,re,sqlite3,unicodedata,urllib.parse,uuid
from meaning_network import MeaningNetwork
def now():return datetime.datetime.now(datetime.timezone.utc).isoformat()
def cleaned(w):
 if not isinstance(w,str):raise ValueError('Podaj słowo.')
 w=unicodedata.normalize('NFC',w.strip())
 if not re.fullmatch(r"[^\W_][\w '\-]{0,79}",w,re.UNICODE):raise ValueError('Podaj słowo lub krótkie hasło, bez adresu internetowego.')
 return w

class NewWordBuffer:
 def __init__(self,root,path=None,fetcher=None,network=None):
  self.root=Path(root);self.path=Path(path or self.root/'runtime/new_words.sqlite');self.path.parent.mkdir(parents=True,exist_ok=True);self.network=network if network is not None else MeaningNetwork(root);self.fetcher=fetcher
  with closing(self.connect()) as db,db:db.executescript('''
   PRAGMA journal_mode=WAL;
   CREATE TABLE IF NOT EXISTS words(id TEXT PRIMARY KEY,profile TEXT,word TEXT,normal TEXT,kind TEXT,topic TEXT,context TEXT,state TEXT,candidates TEXT,selected TEXT,checked TEXT,error TEXT,created TEXT,UNIQUE(profile,normal,kind,topic));
   CREATE INDEX IF NOT EXISTS word_profile ON words(profile,created);
   CREATE TABLE IF NOT EXISTS revisions(id INTEGER PRIMARY KEY,entry TEXT,profile TEXT,before_value TEXT,created TEXT);
  ''')
 def connect(self):
  db=sqlite3.connect(self.path,timeout=10);db.row_factory=sqlite3.Row;return db
 @staticmethod
 def profile(profile):
  if not isinstance(profile,str) or not re.fullmatch(r'[A-Za-z0-9_-]{1,100}',profile):raise ValueError('Nieprawidłowy profil.')
 def _row(self,db,profile,identifier):
  self.profile(profile);row=db.execute('SELECT * FROM words WHERE id=? AND profile=?',(identifier,profile)).fetchone()
  if row is None:raise ValueError('Nie znaleziono wpisu w tym profilu.')
  return dict(row)
 def _save(self,db,row):
  old=self._row(db,row['profile'],row['id']);db.execute('INSERT INTO revisions(entry,profile,before_value,created) VALUES(?,?,?,?)',(row['id'],row['profile'],json.dumps(old,ensure_ascii=False),now()))
  db.execute('UPDATE words SET state=?,candidates=?,selected=?,checked=?,error=?,context=? WHERE id=? AND profile=?',(row['state'],row['candidates'],row['selected'],row['checked'],row['error'],row['context'],row['id'],row['profile']))
 def add(self,profile,word,context='',kind='word',topic='general'):
  self.profile(profile);word=cleaned(word)
  if kind not in ('word','name') or not isinstance(context,str) or len(context)>4000 or not isinstance(topic,str) or not 1<=len(topic)<=160:raise ValueError('Sprawdź rodzaj, temat i długość kontekstu.')
  proposal=self.network.propose(word,context);candidates=proposal['candidates'];identifier=uuid.uuid4().hex
  with closing(self.connect()) as db,db:
   old=db.execute('SELECT id FROM words WHERE profile=? AND normal=? AND kind=? AND topic=?',(profile,word.casefold(),kind,topic)).fetchone()
   if old:return old['id']
   db.execute('INSERT INTO words VALUES(?,?,?,?,?,?,?,?,?,?,?,?,?)',(identifier,profile,word,word.casefold(),kind,topic,context,'NEEDS_CONTEXT' if candidates else 'NEW',json.dumps(candidates,ensure_ascii=False),'',None,'',now()))
  return identifier
 def status(self,profile):
  self.profile(profile)
  with closing(self.connect()) as db:rows=[dict(r) for r in db.execute('SELECT * FROM words WHERE profile=? ORDER BY created DESC LIMIT 500',(profile,))]
  for row in rows:
   row['candidates']=json.loads(row['candidates']);row['selected']=json.loads(row['selected']) if row['selected'] else None
  return dict(entries=rows,weights_changed=False,storage='profile_and_topic_scoped',dictionary_is_graph=True)
 def selected_for(self,profile,word,topic='general'):
  self.profile(profile)
  with closing(self.connect()) as db:
   rows=db.execute("SELECT word,kind,selected FROM words WHERE profile=? AND normal=? AND topic=? AND selected!=''",(profile,word.strip().casefold(),topic)).fetchall()
  if len(rows)!=1:return None
  return dict(word=rows[0]['word'],kind=rows[0]['kind'],meaning=json.loads(rows[0]['selected']),topic=topic)
 def choose(self,profile,identifier,candidate_id):
  with closing(self.connect()) as db,db:
   row=self._row(db,profile,identifier);chosen=next((r for r in json.loads(row['candidates']) if r['id']==str(candidate_id)),None)
   if chosen is None:raise ValueError('Wybierz istniejące znaczenie.')
   row.update(state='SELECTED',selected=json.dumps(chosen,ensure_ascii=False),error='');self._save(db,row)
  return self.status(profile)
 def define(self,profile,identifier,definition,pos=None,topics=None):
  if not isinstance(definition,str) or not 1<=len(definition.strip())<=2000:raise ValueError('Podaj krótkie wyjaśnienie znaczenia.')
  if pos is not None and (not isinstance(pos,str) or not re.fullmatch(r'[a-z_]{1,30}',pos)):raise ValueError('Nieprawidłowa część mowy.')
  if topics is not None and (not isinstance(topics,list) or len(topics)>16 or any(not isinstance(t,str) or not 1<=len(t)<=160 for t in topics)):raise ValueError('Nieprawidłowe tematy słowa.')
  with closing(self.connect()) as db,db:
   row=self._row(db,profile,identifier);chosen=dict(id='user-'+uuid.uuid4().hex,word=row['word'],glosses=[definition.strip()],source='user_definition',topic=row['topic'],context=row['context'],created=now())
   if pos is not None:chosen['pos']=pos
   if topics is not None:chosen['topics']=topics
   row.update(state='USER_DEFINED',selected=json.dumps(chosen,ensure_ascii=False),error='');self._save(db,row)
  return self.status(profile)
 def undo(self,profile,identifier):
  with closing(self.connect()) as db,db:
   self._row(db,profile,identifier);revision=db.execute('SELECT * FROM revisions WHERE entry=? AND profile=? ORDER BY id DESC LIMIT 1',(identifier,profile)).fetchone()
   if revision is None:raise ValueError('Nie ma wcześniejszej wersji.')
   old=json.loads(revision['before_value']);db.execute('UPDATE words SET state=?,candidates=?,selected=?,checked=?,error=?,context=? WHERE id=? AND profile=?',(old['state'],old['candidates'],old['selected'],old['checked'],old['error'],old['context'],identifier,profile));db.execute('DELETE FROM revisions WHERE id=?',(revision['id'],))
  return self.status(profile)
 def check_online(self,profile,identifier):
  with closing(self.connect()) as db:row=self._row(db,profile,identifier)
  word=row['word'];url='https://pl.wiktionary.org/w/api.php?'+urllib.parse.urlencode(dict(action='parse',page=word,prop='wikitext',format='json',redirects=1))
  fetch=self.fetcher
  if fetch is None:
   from si_internet import get
   fetch=get
  try:
   body,encoding,final,kind=fetch(url);data=json.loads(body.decode(encoding));parsed=data.get('parse')
   if not parsed:raise ValueError('Nie znaleziono hasła w źródle.')
   text=parsed['wikitext']['*'];parts=re.split(r'(?m)^==\s*',text);polish=next((p for p in parts if '{{język polski}}' in p.split('\n',1)[0]),None)
   if polish is None:raise ValueError('Nie znaleziono polskiego znaczenia.')
   meaning=polish.split('{{znaczenia}}',1)
   if len(meaning)!=2:raise ValueError('Brak rozpoznanej sekcji znaczeń.')
   section=re.split(r'\n\s*\{\{(?:odmiana|przykłady|składnia|kolokacje|synonimy|antonimy|pokrewne|frazeologia|etymologia|uwagi|tłumaczenia)\}\}',meaning[1],maxsplit=1)[0]
   candidates=[];source='https://pl.wiktionary.org/wiki/'+urllib.parse.quote(parsed.get('title',word).replace(' ','_'),safe='')
   for index,gloss in re.findall(r'(?m)^:\s*\(([^)]+)\)\s*(.+)$',section):
    gloss=re.sub(r'\[\[(?:[^]|]+\|)?([^]]+)\]\]',r'\1',gloss);gloss=re.sub(r'\{\{[^{}]*\}\}','',gloss);gloss=re.sub(r'<[^>]*>','',gloss);gloss=' '.join(gloss.replace("''",'').split())
    if not gloss or len(gloss)>2000:continue
    candidates.append(dict(id=hashlib.sha256((source+'|'+index+'|'+gloss).encode()).hexdigest()[:24],word=parsed.get('title',word),sense_key=index,glosses=[gloss],source=source,checked_at=now(),content_sha256=hashlib.sha256(body).hexdigest()))
   if not candidates:raise ValueError('Nie udało się bezpiecznie wydzielić znaczeń. Potrzebne wyjaśnienie użytkownika.')
   with closing(self.connect()) as db,db:
    current=self._row(db,profile,identifier);current.update(candidates=json.dumps(candidates,ensure_ascii=False),checked=now(),error='')
    # A check updates proposals; a chosen contextual meaning is never overwritten.
    current['state']='REVIEW' if current['selected'] else 'NEEDS_CONTEXT';self._save(db,current)
  except (ValueError,OSError,KeyError,TypeError) as error:
   with closing(self.connect()) as db,db:
    current=self._row(db,profile,identifier);current.update(checked=now(),error=str(error))
    if not current['selected']:current['state']='NEEDS_EXPLANATION'
    self._save(db,current)
  return self.status(profile)
 def manage(self,profile,data):
  action=data.get('action','status')
  if action=='status':return self.status(profile)
  if action=='add':
   identifier=self.add(profile,data.get('word'),data.get('context',''),data.get('kind','word'),data.get('topic','general'))
   return self.check_online(profile,identifier) if data.get('consult_web',True) else self.status(profile)
  if action=='check':return self.check_online(profile,data.get('id'))
  if action=='choose':return self.choose(profile,data.get('id'),data.get('candidate_id'))
  if action=='define':return self.define(profile,data.get('id'),data.get('definition'))
  if action=='undo':return self.undo(profile,data.get('id'))
  raise ValueError('Nieznane działanie schowka słów.')
