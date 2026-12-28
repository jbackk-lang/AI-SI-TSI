from pathlib import Path
import sqlite3,json,hashlib,re,heapq,collections
W=Path(__file__).resolve().parent;R=W/'language-foundation-20261023';R.mkdir(exist_ok=True)
db=Path((str(__import__('pathlib').Path(__file__).resolve().parents[1] / 'tsi_general/data/offline_dictionary/dictionary.sqlite')))
c=sqlite3.connect(db.as_uri()+'?mode=ro',uri=True);chosen=[];counts=collections.Counter()
for word,pos,senses,source in c.execute('select word,pos,senses,source from entries'):
 if not re.fullmatch(r'[a-ząćęłńóśźż][a-ząćęłńóśźż -]{1,35}',word):continue
 if pos not in ('noun','verb','adj','adv'):continue
 for sense in json.loads(senses):
  if set(sense.get('tags',[]))&{'obsolete','archaic','form-of','abbreviation','dialectal'}:continue
  texts=sense.get('glosses',[])
  if not texts:continue
  gloss=re.sub(r'\s+',' ',texts[-1]).strip(' ;.')
  if not 30<=len(gloss)<=240 or len(gloss.split())<5:continue
  if any(x in gloss for x in ('{{','}}','[[',']]','→','⇢')):continue
  score=int(hashlib.sha256((word+'\0'+gloss).encode()).hexdigest(),16)
  entry=(score,word,pos,gloss,source)
  if len(chosen)<12000:heapq.heappush(chosen,entry)
  elif score>chosen[0][0]:heapq.heapreplace(chosen,entry)
  break
c.close();data={'train':[],'dev':[],'test':[]};seen=set()
for score,word,pos,gloss,source in sorted(chosen,reverse=True):
 if word in seen:continue
 seen.add(word);bucket=int(hashlib.sha256(word.encode()).hexdigest()[:8],16)%10;split='dev' if bucket==8 else 'test' if bucket==9 else 'train'
 answer=gloss[0].upper()+gloss[1:]+'.'
 data[split].append({'prompt':f'Tekst słownika: {word} — {gloss}.\nPytanie: Co oznacza tutaj słowo „{word}”?','answer':answer,'kind':'source_reading','lemma':word,'pos':pos,'source_url':source})
 if split=='train':data[split].append({'prompt':f'Co oznacza słowo „{word}”?','answer':answer,'kind':'definition_learning','lemma':word,'pos':pos,'source_url':source})
manifest={'database_sha256':hashlib.sha256(db.read_bytes()).hexdigest(),'distinct_lemmas':len(seen),'rows':{s:len(v) for s,v in data.items()},'split':'disjoint lemmas; development and test use provided definitions','attribution':'Polski Wikislownik / Wiktextract / Kaikki; per-entry source_url retained','scope':'Polish language foundation, source reading and lexical definitions; definition-learning examples excluded from unseen-knowledge scoring'}
for split,rows in data.items():(R/(split+'.json')).write_text(json.dumps(rows,ensure_ascii=False),encoding='utf-8')
(R/'manifest.json').write_text(json.dumps(manifest,ensure_ascii=False,indent=2),encoding='utf-8');print(json.dumps(manifest,ensure_ascii=False),flush=True)
