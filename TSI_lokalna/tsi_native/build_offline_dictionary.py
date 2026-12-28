"""Build a bounded local Polish Wiktionary index, retaining sense provenance."""
from pathlib import Path
import urllib.request,urllib.parse,re,gzip,json,sqlite3,hashlib,time
W=Path(__file__).parent/'offline-dictionary-v1';W.mkdir(exist_ok=True)
index='https://kaikki.org/dictionary/rawdata.html'
html=urllib.request.urlopen(index,timeout=30).read().decode()
href=next(v for v in re.findall(r'href=[\"\']([^\"\']+)',html) if v.endswith('/pl-extract.jsonl.gz') or v=='pl-extract.jsonl.gz')
url=urllib.parse.urljoin(index,href);assert urllib.parse.urlsplit(url).hostname=='kaikki.org'
raw=W/'pl-extract.jsonl.gz'
if not raw.exists():
 with urllib.request.urlopen(url,timeout=60) as response,raw.open('wb') as out:
  size=0;last=0
  while True:
   block=response.read(1024*1024)
   if not block:break
   size+=len(block)
   if size>220*1024*1024:raise ValueError('Download exceeds expected bounded size')
   out.write(block)
   if size-last>=24*1024*1024:print(json.dumps({'download_mb':round(size/1048576)}),flush=True);last=size
db=W/'dictionary.sqlite'
if db.exists():raise RuntimeError('Preserve an earlier dictionary index')
c=sqlite3.connect(db);c.executescript('CREATE TABLE entries(id INTEGER PRIMARY KEY,word TEXT,normal TEXT,pos TEXT,senses TEXT,forms TEXT,synonyms TEXT,source TEXT);CREATE INDEX by_normal ON entries(normal);CREATE TABLE forms(form TEXT,entry INTEGER);CREATE INDEX by_form ON forms(form);')
count=0;unpacked=0;languages={};start=time.time();batch=[];formbatch=[]
with gzip.open(raw,'rt',encoding='utf-8') as f:
 for line in f:
  unpacked+=len(line)
  if unpacked>1600*1024*1024 or len(line)>16*1024*1024:raise ValueError('Unexpected expanded dictionary size')
  row=json.loads(line);lang=row.get('lang_code');languages[lang]=languages.get(lang,0)+1
  if lang!='pl':continue
  word=row.get('word','');senses=[]
  for sense in row.get('senses',[]):
   gloss=sense.get('glosses',[])
   if not gloss:continue
   senses.append({'glosses':gloss,'tags':sense.get('tags',[]),'examples':[{'text':v.get('text',''),'ref':v.get('ref','')} for v in sense.get('examples',[])[:4]]})
  if not word or not senses:continue
  count+=1;forms=list(dict.fromkeys(v.get('form','') for v in row.get('forms',[]) if v.get('form')))
  synonyms=list(dict.fromkeys(v.get('word','') for v in row.get('synonyms',[]) if v.get('word')))
  source='https://pl.wiktionary.org/wiki/'+urllib.parse.quote(word.replace(' ','_'),safe='')
  batch.append((count,word,word.casefold(),row.get('pos',''),json.dumps(senses,ensure_ascii=False),json.dumps(forms,ensure_ascii=False),json.dumps(synonyms,ensure_ascii=False),source))
  formbatch.extend((v.casefold(),count) for v in forms)
  if len(batch)>=1000:
   c.executemany('INSERT INTO entries VALUES(?,?,?,?,?,?,?,?)',batch);c.executemany('INSERT INTO forms VALUES(?,?)',formbatch);c.commit();batch=[];formbatch=[]
  if count%20000==0:print(json.dumps({'indexed':count,'seconds':round(time.time()-start,1)}),flush=True)
if batch:c.executemany('INSERT INTO entries VALUES(?,?,?,?,?,?,?,?)',batch);c.executemany('INSERT INTO forms VALUES(?,?)',formbatch);c.commit()
assert count>10000
meta={'name':'Polski Wikisłownik via Wiktextract/Kaikki','source_index':index,'download_url':url,'language':'pl','entries':count,'distinct_words':c.execute('select count(distinct normal) from entries').fetchone()[0],'forms':c.execute('select count(*) from forms').fetchone()[0],'database_bytes':db.stat().st_size,'download_sha256':hashlib.sha256(raw.read_bytes()).hexdigest(),'license_notice':'Wiktionary contributors; preserve attribution and applicable Wikimedia text reuse terms. See source article history and https://foundation.wikimedia.org/wiki/Policy:Terms_of_Use','extractor':'Wiktextract / Kaikki; Tatu Ylonen (2022), Wiktionary as Machine-Readable Structured Data','offline':True,'neural_weights_trained':False}
c.close();meta['sha256']=hashlib.sha256(db.read_bytes()).hexdigest();(W/'manifest.json').write_text(json.dumps(meta,ensure_ascii=False,indent=2),encoding='utf-8')
print(json.dumps(meta,ensure_ascii=False),flush=True)
