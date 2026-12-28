"""Offline attributed language examples; no live web loop or automatic promotion."""
import hashlib,json,random,re,sqlite3
from pathlib import Path
W=Path(__file__).resolve().parent;R=W/'language-extension-20261026-v1';R.mkdir(exist_ok=True)
assert not (R/'data.json').exists(),'Preserve prepared corpus'
db=Path((str(__import__('pathlib').Path(__file__).resolve().parents[1] / 'tsi_general/data/offline_dictionary/dictionary.sqlite')));conn=sqlite3.connect(db.as_uri()+'?mode=ro',uri=True)
excluded_tags={'archaic','obsolete','rare','dated','offensive','vulgar','derogatory','form-of','alt-of'};candidates=[]
for word,senses,source in conn.execute("SELECT word,senses,source FROM entries WHERE pos='noun'"):
 if not re.fullmatch(r'[a-ząćęłńóśźż]{3,18}',word):continue
 for sense in json.loads(senses):
  if excluded_tags&set(sense.get('tags',[])):continue
  glosses=sense.get('glosses',[])
  if not glosses:continue
  gloss=glosses[-1].strip()
  if not 25<=len(gloss)<=170 or not 5<=len(gloss.split())<=27:continue
  if re.search(r'\b(?:rzecz\.|forma|odmiana|skrót|zob\.|odczas\.|liczba mnoga)\b',gloss,re.I) or any(s in gloss for s in ('http','[',']','{','}')):continue
  examples=[e['text'].strip() for e in sense.get('examples',[]) if not e.get('ref') and 5<=len(e.get('text','').split())<=25 and 20<=len(e.get('text',''))<=160]
  if not examples:continue
  example=examples[0]
  if any(s in example for s in ('http','[',']','{','}')):continue
  candidates.append(dict(word=word,definition=gloss,example=example,source=source));break
by_word={}
for c in candidates:by_word.setdefault(c['word'],c)
pool=list(by_word.values());random.Random(261031).shuffle(pool);pool=pool[:2200];splits={'train':[],'dev':[],'held':[]}
for i,item in enumerate(pool):
 split='train' if i%10<8 else 'dev' if i%10==8 else 'held';word=item['word'];definition=item['definition'].rstrip('.');example=item['example'];example=example if example[-1] in '.!?' else example+'.'
 turns=[dict(user=f'Wyjaśnij jedno ze znaczeń słowa „{word}”.',answer=f'{word[0].upper()+word[1:]} to {definition}.'),dict(user='Pokaż użycie tego słowa w zdaniu.',answer=example)]
 splits[split].append(dict(id=f'offline-lexical-{i}',topic='dictionary_language_and_examples',word=word,source=item['source'],turns=turns))
assert not {x['word'] for x in splits['train']}&{x['word'] for x in splits['dev']+splits['held']}
license_source=json.loads((W/'data/entry_lexicon/provenance.json').read_text(encoding='utf-8'))['source_manifest']
result=dict(scope='Prepared offline training data only; not yet trained',episodes={k:len(v) for k,v in splits.items()},turns={k:2*len(v) for k,v in splits.items()},source_database_sha256=hashlib.sha256(db.read_bytes()).hexdigest(),source_provenance=license_source,filters='Nouns; substantive short definitions; usage examples without external literary attribution; separate headwords across splits; complete text, no truncation',live_internet_used=False,weights_changed=False)
(R/'data.json').write_text(json.dumps(splits,ensure_ascii=False,indent=2),encoding='utf-8');(R/'manifest.json').write_text(json.dumps(result,ensure_ascii=False,indent=2),encoding='utf-8');print(json.dumps({k:v for k,v in result.items() if k!='source_provenance'},ensure_ascii=False),flush=True)
