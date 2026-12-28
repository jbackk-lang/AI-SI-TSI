"""Rebuild sense-scoped lexical branches from the already downloaded source.

Separate words, grammatical entries, meanings, topic tags and source-indexed
relations. Never spread entry-wide synonyms over every sense. No neural training.
"""
from pathlib import Path
import gzip,hashlib,json,sqlite3,time,urllib.parse
W=Path(__file__).resolve().parent;R=W/'meaning-network-20261025';R.mkdir(exist_ok=True)
raw=W/'offline-dictionary-v1/pl-extract.jsonl.gz';original=W/'offline-dictionary-v1/dictionary.sqlite';db=R/'network.sqlite'
assert not db.exists(),'Keep previous network'
c=sqlite3.connect(db);c.executescript('''
 PRAGMA journal_mode=WAL;
 CREATE TABLE lexemes(id INTEGER PRIMARY KEY,word TEXT,normal TEXT,pos TEXT,source TEXT,metadata TEXT);
 CREATE INDEX lexeme_word ON lexemes(normal);
 CREATE TABLE senses(id INTEGER PRIMARY KEY,lexeme INTEGER,sense_key TEXT,detail TEXT);
 CREATE INDEX senses_parent ON senses(lexeme);
 CREATE TABLE edges(id INTEGER PRIMARY KEY,lexeme INTEGER,sense_key TEXT,kind TEXT,target TEXT,detail TEXT);
 CREATE INDEX edge_scope ON edges(lexeme,sense_key);
 CREATE TABLE topics(sense INTEGER,topic TEXT,PRIMARY KEY(sense,topic));
 CREATE INDEX topic_name ON topics(topic);
 CREATE TABLE names(lexeme INTEGER PRIMARY KEY,category TEXT,provenance TEXT);
''')
count=0;sense_count=0;edge_count=0;unscoped=0;topic_count=0;name_count=0;started=time.monotonic()
relations=('synonyms','antonyms','hypernyms','hyponyms','holonyms','meronyms','related','derived','proverbs')
with gzip.open(raw,'rt',encoding='utf-8') as stream:
 for line in stream:
  row=json.loads(line)
  if row.get('lang_code')!='pl':continue
  word=row.get('word','');senses=[s for s in row.get('senses',[]) if s.get('glosses')]
  if not word or not senses:continue
  count+=1;url='https://pl.wiktionary.org/wiki/'+urllib.parse.quote(word.replace(' ','_'),safe='')
  metadata={k:row[k] for k in ('pos_title','tags','categories','etymology_texts') if k in row}
  c.execute('INSERT INTO lexemes VALUES(?,?,?,?,?,?)',(count,word,word.casefold(),row.get('pos',''),url,json.dumps(metadata,ensure_ascii=False)))
  for index,sense in enumerate(senses):
   sense_count+=1;key=str(sense.get('sense_index') or 'unindexed-'+str(index+1))
   # All sense fields and example provenance survive; no word-level merging.
   c.execute('INSERT INTO senses VALUES(?,?,?,?)',(sense_count,count,key,json.dumps(sense,ensure_ascii=False)))
   for topic in sense.get('topics',[]):c.execute('INSERT OR IGNORE INTO topics VALUES(?,?)',(sense_count,topic));topic_count+=1
   for kind in relations:
    for edge in sense.get(kind,[]):
     target=edge.get('word') if isinstance(edge,dict) else str(edge)
     if target:c.execute('INSERT INTO edges(lexeme,sense_key,kind,target,detail) VALUES(?,?,?,?,?)',(count,key,kind,target,json.dumps(edge,ensure_ascii=False)));edge_count+=1
  for kind in relations:
   for edge in row.get(kind,[]):
    target=edge.get('word') if isinstance(edge,dict) else str(edge)
    if not target:continue
    key=str(edge.get('sense_index','')) if isinstance(edge,dict) else ''
    if not key:unscoped+=1
    c.execute('INSERT INTO edges(lexeme,sense_key,kind,target,detail) VALUES(?,?,?,?,?)',(count,key,kind,target,json.dumps(edge,ensure_ascii=False)));edge_count+=1
  if row.get('pos')=='name':
   # A proper name is not automatically a person's name: preserve ambiguity.
   text=' '.join(' '.join(s.get('glosses',[])) for s in senses).casefold()
   category='given_name' if 'imię' in text or 'imie' in text else 'proper_name_unclassified'
   c.execute('INSERT INTO names VALUES(?,?,?)',(count,category,'dictionary senses; no inferred person/place conversion'));name_count+=1
  if count%10000==0:c.commit();print(json.dumps(dict(lexemes=count,senses=sense_count,edges=edge_count,seconds=round(time.monotonic()-started,1))),flush=True)
c.commit();legacy=sqlite3.connect(original.as_uri()+'?mode=ro',uri=True)
assert count==legacy.execute('SELECT count(*) FROM entries').fetchone()[0]
for index in (5,541,3271,4127,4128,count):
 assert c.execute('SELECT word,pos FROM lexemes WHERE id=?',(index,)).fetchone()==legacy.execute('SELECT word,pos FROM entries WHERE id=?',(index,)).fetchone(),index
stats=dict(schema='tsi.meaning-network/1',lexemes=count,normalized_words=c.execute('SELECT count(distinct normal) FROM lexemes').fetchone()[0],
 senses=sense_count,edges=edge_count,unscoped_edges=unscoped,topic_links=topic_count,proper_name_entries=name_count,
 given_name_entries=c.execute("SELECT count(*) FROM names WHERE category='given_name'").fetchone()[0],
 source='https://kaikki.org/dictionary/rawdata.html',raw_source_sha256=hashlib.sha256(raw.read_bytes()).hexdigest(),
 existing_morphology_rows=legacy.execute('SELECT count(*) FROM forms').fetchone()[0],existing_entry_ids_preserved=True,
 unscoped_edges_used_as_sense_evidence=False,neural_weights_changed=False,seconds=round(time.monotonic()-started,1))
c.execute('PRAGMA wal_checkpoint(TRUNCATE)');c.close();legacy.close();stats['database_bytes']=db.stat().st_size
(R/'manifest.json').write_text(json.dumps(stats,ensure_ascii=False,indent=2),encoding='utf-8');print(json.dumps(stats,ensure_ascii=False),flush=True)
