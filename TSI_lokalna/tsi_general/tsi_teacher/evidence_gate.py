"""One explainable evidence gate for every knowledge route.

This is a lexical/structural semantic check, not a trained entailment model.
It separates topic coverage, requested answer slots and source provenance.
"""
import re,sqlite3
from functools import lru_cache
from pathlib import Path

STOP=set('co to jest są czy jak jaki jaka jakie który która które kiedy gdzie kto kogo komu ile dlaczego czym czymże się sie w we z ze i a na o do od po za dla oraz mój moja moje the a an is are was what who whom where which when how why my of in on to for and about please proszę wyjaśnij wyjasnij opowiedz explain tell wyszukaj znajdź znajdz szukaj search find lookup termin słowo slowo pojęcie pojecie word term github'.split())
# These are content nouns outside the command prefix; stripping them globally
# loses such subjects as a user's appointment ("mój termin").
STOP.difference_update({'termin','słowo','slowo','pojęcie','pojecie','word','term'})
SLOTS={
 'actor':r'(?i)^\s*(kto|who)\b',
 'location':r'(?i)\b(gdzie|where)\b',
 'time':r'(?i)\b(kiedy|o której|when|what time)\b',
 'quantity':r'(?i)\b(ile|how many|how much)\b',
 'reason':r'(?i)\b(dlaczego|czemu|why)\b',
 'comparison':r'(?i)\b(różni|roznica|różnica|różnice|różnią|difference|compare|versus)\b',
 'procedure':r'(?i)\b(jak (?:zrobić|wykonać|obliczyć|używać)|how (?:to|do|can))\b',
 'definition':r'(?i)\b(co (?:to jest|znaczy|oznacza)|czym jest|what is|define|wyjaśnij)\b',
}
MARKERS={
 'location':r'(?i)\b(w|we|na|przy|obok|in|at|near)\s+[^\W\d_]+',
 'time':r'(?i)\b(?:\d{1,2}[:.]\d{2}|\d{4}-\d{2}-\d{2}|\d{1,2}[./]\d{1,2}(?:[./]\d{2,4})?|poniedział\w*|wtorek|środ\w*|czwart\w*|piąt\w*|sobot\w*|niedziel\w*|jutro|dzisiaj|today|tomorrow|monday|tuesday|wednesday|thursday|friday|saturday|sunday|january|february|marca|kwietnia|maja|czerwca|lipca|sierpnia|września|października|listopada|grudnia)\b',
 'quantity':r'\b\d+(?:[.,]\d+)?\b',
 'reason':r'(?i)\b(ponieważ|dlatego|gdyż|powod\w*|wynika|because|due to|caus\w*)\b',
 'comparison':r'(?i)\b(różn\w*|natomiast|podczas gdy|zawiera|obejmuje|jedynie|tylko|unlike|whereas|while|contains|only|both|differs)\b',
 'procedure':r'(?i)(?:\b(?:najpierw|następnie|potem|krok|podstaw|oblicz|wybierz|first|then|step|select|calculate)\b|(?:^|\n)\s*\d+[.)])',
}

def tokens(text):return re.findall(r'[^\W_]+',text.casefold())

class LexicalResolver:
 def __init__(self,root=None,lookup=None):self.root=Path(root) if root else None;self.custom=lookup
 @lru_cache(maxsize=2048)
 def entries(self,word):
  if self.custom:return self.custom(word) or []
  if not self.root:return []
  try:
   from offline_dictionary import OfflineDictionary
   return OfflineDictionary(self.root).lookup(word)
  except (ImportError,OSError,ValueError,sqlite3.Error):return []
 @lru_cache(maxsize=4096)
 def lemmas(self,word):
  return frozenset([word]+[r['word'].casefold() for r in self.entries(word) if r.get('word')])
 def concepts(self,word,context):
  forms=set(self.lemmas(word));branches=[]
  for row in self.entries(word):
   for sense in row.get('senses',[]):
    related=set()
    for edge in sense.get('relations',[]):
     if edge.get('kind') in ('synonyms','synonym') and isinstance(edge.get('target'),str):related.update(tokens(edge['target']))
    related.update(v.casefold() for v in row.get('synonyms',[]) if isinstance(v,str) and len(tokens(v))==1)
    clues=set(tokens(' '.join(sense.get('glosses',[])+sense.get('topics',[]))))
    branches.append((len(clues&context),related))
  if len(branches)==1:forms.update(branches[0][1])
  elif branches:
   branches.sort(key=lambda b:b[0],reverse=True)
   if branches[0][0]>0 and branches[0][0]>branches[1][0]:forms.update(branches[0][1])
  return forms

class EvidenceGate:
 def __init__(self,root=None,lookup=None):self.lexicon=LexicalResolver(root,lookup)
 def frame(self,question,topic=None):
  raw=question.strip();subject=(topic or question).strip()
  from .request_frame import procedure_frame
  procedure=procedure_frame(raw)
  if procedure:subject=procedure['subject']
  values=[t for t in dict.fromkeys(tokens(subject)) if len(t)>2 and t not in STOP and not t.isdecimal()][:24]
  identifiers=re.findall(r'\b[A-Z][A-Z0-9]{2,}(?:-[A-Z0-9]+)*\b',subject)
  identifier_terms=set(t for x in identifiers for t in tokens(x))
  # Hyphenated identifier components are a single required subject.
  context=set(values);concepts=[dict(term=t,forms=sorted(self.lexicon.concepts(t,context-{t}))) for t in values if t not in identifier_terms]
  intent='procedure' if procedure else next((name for name,pattern in SLOTS.items() if re.search(pattern,raw)),'lookup')
  return dict(question=raw,topic=subject,intent=intent,concepts=concepts,identifiers=identifiers,
   years=re.findall(r'\b(?:19|20)\d{2}\b',subject),negated=bool(re.search(r'(?i)\b(bez|without)\b',raw)))
 def _coverage(self,frame,text):
  words=set(tokens(text));lemmas=set(words)
  for word in list(words)[:200]:
   if word not in STOP:lemmas.update(self.lexicon.lemmas(word))
  matched=[];missing=[]
  for concept in frame['concepts']:
   (matched if lemmas&set(concept['forms']) else missing).append(concept['term'])
  for identifier in frame['identifiers']:
   (matched if set(tokens(identifier))<=words else missing).append(identifier)
  n=len(matched)+len(missing)
  return matched,missing,len(matched)/n if n else 0.0
 def assess(self,frame,text,title='',source='',candidate=False):
  body=str(text or '')[:16000];title=str(title or '')[:500]
  matched,missing,coverage=self._coverage(frame,title+' '+body)
  reasons=[];slots=[]
  if source=='dictionary_example' and frame['intent'] in ('actor','time','location','quantity'):reasons.append('lexical_example_not_event_evidence')
  missing_ids=[v for v in frame['identifiers'] if v in missing]
  if missing_ids:reasons.append('subject_identifier_missing')
  if coverage<(.35 if candidate else .6):reasons.append('topic_not_supported')
  if not candidate:
   if len(tokens(body))<3:slots.append('source_content')
   if len(set(tokens(body))-set(tokens(frame['topic']))-STOP)<2:slots.append('explanatory_content')
   pattern=MARKERS.get(frame['intent'])
   if pattern and not re.search(pattern,body):slots.append(frame['intent'])
   if any(year not in body for year in frame['years']):slots.append('requested_year')
   if re.search(r'(?i)\b(najdłuższ\w*|longest|największ\w*|largest)\b',frame['question']) and not re.search(r'(?i)\b(najdłuższ\w*|longest|największ\w*|largest)\b',body):slots.append('superlative')
   if frame['negated'] and not re.search(r'(?i)\b(bez|without|nie zawiera|does not contain)\b',body):slots.append('negative_condition')
  decision='reject' if reasons else 'partial' if slots else 'accept'
  # Keep an actual passage, so relevance can be inspected independently of scores.
  passages=[p.strip() for p in re.split(r'\n\s*\n',body) if p.strip()]
  passage=max(passages,key=lambda p:(self._coverage(frame,p)[2],len(tokens(p))),default='')[:1000]
  return dict(schema='tsi.evidence-gate/1',decision=decision,intent=frame['intent'],topic=frame['topic'],
   topic_coverage=round(coverage,3),matched_concepts=matched,missing_concepts=missing,
   missing_slots=slots,reasons=reasons,source=source,supporting_passage=passage,
   method='local_lexical_graph_and_answer_slots',factual_truth_verified=False)
