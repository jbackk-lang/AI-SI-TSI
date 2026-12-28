"""Locate sense-specific dictionary evidence for short natural questions."""
import re
from dialogue_service import STOP,fold

QUESTION={'jaki','jaka','jakie','jak','ile','czym','co','czy','kto','gdzie','kiedy','wynosi','wynosic','jest','byc','podaj','wyjasnij','prosze'}
class DictionaryInquiry:
 def __init__(self,network,morphology):self.network=network;self.morphology=morphology;self.cache={}
 def terms(self,text):
  terms=set();heads=[]
  for word in re.findall(r'[^\W\d_]+',text,re.UNICODE):
   if fold(word) in STOP|QUESTION:continue
   if word not in self.cache:self.cache[word]=self.morphology.lookup(word)
   rows=[r for r in self.cache[word] if r.get('known') and r.get('kind') in ('subst','depr','adj','adv','inf','fin','praet')]
   lemmas={r['lemma'].casefold() for r in rows if fold(r['lemma']) not in STOP|QUESTION}
   terms.update(lemmas or {word.casefold()})
   heads.extend(r['lemma'].casefold() for r in rows if r.get('kind') in ('subst','depr'))
  return terms,list(dict.fromkeys(heads))
 def find(self,text):
  if len(text)>300 or re.search(r'\d|[=+*/^]',text) or len(text.split())>18:return None
  if not text.rstrip().endswith('?'):return None
  query,heads=self.terms(text)
  if len(query)<2:return None
  hits=[];seen=set()
  for head in heads[:8]:
   for branch in self.network.lookup(head):
    passages=[(g,'definition') for g in branch['glosses']]+[(e.get('text',''),'example') for e in branch['examples']]
    for passage,kind in passages:
     if not passage or '?' in passage:continue
     terms,_=self.terms(passage);matched=query&terms
     if len(matched)<2:continue
     key=(branch['id'],passage)
     if key in seen:continue
     seen.add(key);hits.append(dict(word=branch['word'],sense_id=branch['id'],source=branch['source'],passage=passage,kind=kind,matched=sorted(matched),missing=sorted(query-terms)))
  complete=[r for r in hits if not r['missing']]
  if not complete:return None
  # Return evidence with its sense, never merge meanings or persist a choice.
  complete=complete[:3]
  answer='W słowniku znalazłem:\n'+'\n'.join('„'+r['passage']+'” — '+r['word'] for r in complete)
  return dict(status='dictionary_evidence',answer=answer,answer_language='pl',dictionary_evidence=complete,lexical_understanding=dict(scope='sense_scoped_dictionary_evidence',weights_changed=False,automatic_sense_selection=False),answer_verified=False)
