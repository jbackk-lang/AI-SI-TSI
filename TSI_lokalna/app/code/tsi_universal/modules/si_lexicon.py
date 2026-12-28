"""Shared TSI matrices first; the preserved SJP database supplies additional morphology."""
from pathlib import Path
import sqlite3,re
from language_service import LanguageService
ROOT=Path(__file__).parent.parent
MATRICES=LanguageService(ROOT)
class Lexicon:
 def __init__(self):
  p=ROOT/'runtime/lexicon.sqlite'
  self.connection=sqlite3.connect(p.resolve().as_uri()+'?mode=ro',uri=True,check_same_thread=False) if p.exists() else None
 def lookup(self,word):
  lemmas={r['lemma'] for r in MATRICES.morphology().lookup(word)}
  if self.connection:lemmas.update(x[0] for x in self.connection.execute('select lemma from forms where form=? order by lemma',(word.lower(),)))
  return sorted(lemmas)
 def analyze(self,text):
  words=list(dict.fromkeys(re.findall(r'[^\W\d_]+',text.lower(),re.UNICODE)))[:200]
  return {'primary_source':'TSI sentence/POS matrices + SJP.PL morphology','tokens':[{'word':w,'lemmas':self.lookup(w),'matrix_analyses':MATRICES.lookup(w)} for w in words]}
_INSTANCE=None
def analyze(text):
 global _INSTANCE
 if _INSTANCE is None:_INSTANCE=Lexicon()
 return _INSTANCE.analyze(text)
