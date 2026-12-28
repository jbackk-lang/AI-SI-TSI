"""Source-bound topic lessons; persistent lexical practice, no weight updates."""
from pathlib import Path
from contextlib import closing
import collections,hashlib,json,re,sqlite3,uuid
from new_word_buffer import now
from dialogue_service import sentences,summarize,STOP,fold

class TopicLessons:
 def __init__(self,buffer):
  self.buffer=buffer;self.path=buffer.path.parent/'topic_lessons.sqlite'
  with closing(self.connect()) as db,db:
   db.execute('CREATE TABLE IF NOT EXISTS lessons(id TEXT PRIMARY KEY,profile TEXT,topic TEXT,payload TEXT,created TEXT)')
 def connect(self):return sqlite3.connect(self.path,timeout=10)
 def create(self,profile,topic,text='',url='',focus_words=None):
  self.buffer.profile(profile)
  if not isinstance(topic,str) or not 1<=len(topic.strip())<=160:raise ValueError('Podaj temat lekcji.')
  if not isinstance(text,str) or not isinstance(url,str) or bool(text.strip())==bool(url.strip()):raise ValueError('Podaj tekst albo adres źródła.')
  if focus_words is not None and (not isinstance(focus_words,list) or len(focus_words)>24 or any(not isinstance(w,str) for w in focus_words)):raise ValueError('Wybierz najwyżej 24 słowa.')
  source=dict(url='',checked_at=now(),status='user_supplied_material')
  if url:
   from si_internet import read_page
   source=read_page(url);text=source['excerpt']
  text=text.strip()
  if not text or len(text)>20000:raise ValueError('Tekst lekcji powinien mieć od 1 do 20000 znaków.')
  topic=topic.strip();counts=collections.Counter(w.casefold() for w in re.findall(r'[^\W\d_]{3,}',text,re.UNICODE) if fold(w) not in STOP)
  words=focus_words if focus_words is not None else [w for w,_ in counts.most_common(48)]
  lexical=[]
  for word in dict.fromkeys(words):
   proposal=self.buffer.network.propose(word,text)
   selected=self.buffer.selected_for(profile,word,topic)
   # Existing branches remain proposals until the user chooses a sense.
   identifier=self.buffer.add(profile,word,text[:4000],topic=topic)
   lexical.append(dict(word=word,entry_id=identifier,known=proposal['meaning_known'],candidate_count=len(proposal['candidates']),suggested_sense=proposal['suggested_sense'],selected=selected,state='SELECTED' if selected else 'NEEDS_CONTEXT' if proposal['meaning_known'] else 'UNKNOWN'))
  # Keep introductory context and complete lists together. Ranking individual
  # newline fragments can detach a definition from its preceding colon.
  paragraphs=[p.strip() for p in re.split(r'\n\s*\n',text) if p.strip()]
  passages=paragraphs[:2] if len(paragraphs)>1 else sentences(text)[:3]
  summary='\n\n'.join(passages)
  source.update(excerpt=text,excerpt_sha256=hashlib.sha256(text.encode()).hexdigest())
  payload=dict(id=uuid.uuid4().hex,topic=topic,source=source,summary=summary,summary_method='introductory_extract',summary_passages=passages,words=lexical,weights_changed=False,world_facts_verified=False,created=now())
  with closing(self.connect()) as db,db:db.execute('INSERT INTO lessons VALUES(?,?,?,?,?)',(payload['id'],profile,topic,json.dumps(payload,ensure_ascii=False),payload['created']))
  return payload
 def get(self,profile,identifier):
  self.buffer.profile(profile)
  with closing(self.connect()) as db:row=db.execute('SELECT payload FROM lessons WHERE id=? AND profile=?',(identifier,profile)).fetchone()
  if row is None:raise ValueError('Nie znaleziono lekcji w tym profilu.')
  payload=json.loads(row[0])
  for word in payload['words']:
   word['selected']=self.buffer.selected_for(profile,word['word'],payload['topic'])
   if word['selected']:word['state']='SELECTED'
  return payload
 def list(self,profile):
  self.buffer.profile(profile)
  with closing(self.connect()) as db:rows=db.execute('SELECT id,topic,created FROM lessons WHERE profile=? ORDER BY created DESC LIMIT 100',(profile,)).fetchall()
  return dict(lessons=[dict(id=r[0],topic=r[1],created=r[2]) for r in rows],weights_changed=False)
 def ask(self,profile,identifier,question,morphology):
  from lesson_reader import LessonReader
  return LessonReader(morphology).ask(self.get(profile,identifier),question)
