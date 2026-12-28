"""Explicit courtesy rules; complete acts only, never discard an embedded task."""
import json
from pathlib import Path
import re
import unicodedata

def fold(text):return ''.join(c for c in unicodedata.normalize('NFKD',text.casefold().replace('ł','l')) if not unicodedata.combining(c))

def reply(text,language='pl'):
 if language not in ('pl','en'):raise ValueError('Language must be pl or en')
 if not isinstance(text,str) or not text.strip() or len(text)>500:return None
 # Quotes, digits, colons and formula operators belong to the ordinary task.
 if re.search(r'[^\w\s.,!?]',text) or any(c.isdigit() or c=='_' for c in text):return None
 rules=json.loads((Path(__file__).parent/'data/grammar/courtesy.json').read_text(encoding='utf-8'))
 words=re.findall(r'[^\W\d_]+',fold(text));phrases=[]
 for act,values in rules['phrases'].items():
  for phrase in values:phrases.append((fold(phrase).split(),act))
 phrases.sort(key=lambda pair:-len(pair[0]));acts=[];position=0
 while position<len(words):
  match=next(((tokens,act) for tokens,act in phrases if words[position:position+len(tokens)]==tokens),None)
  if match is None:break
  tokens,act=match;acts.append(act);position+=len(tokens)
 if position!=len(words) or not words:
  insults={fold(w) for w in rules['insults']};profanity={fold(w) for w in rules['profanity']};address={fold(w) for w in rules['address_words']}
  if ' '.join(words) in {fold(v) for v in rules.get('hostile_phrases',[])}:acts=['boundary']
  elif words and set(words)<=insults|profanity|address and set(words)&insults:acts=['boundary']
  elif words and set(words)<=profanity:acts=['frustration']
  else:return None
 acts=list(dict.fromkeys(acts));answer=' '.join(rules['responses'][language][act] for act in acts)
 return dict(status='courtesy_result',answer=answer,text=answer,answer_language=language,response_language=language,
  courtesy_acts=acts,answer_path='explicit_courtesy_rules',raw_reader_generation_used=False,context_preserved=True)
