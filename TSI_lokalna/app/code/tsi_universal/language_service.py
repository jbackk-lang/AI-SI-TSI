"""Shared matrix dictionary: sentence master, POS children, meanings and morphology."""
import json,sys,importlib.util,hashlib,re
from pathlib import Path

class LanguageService:
 def __init__(self,root):
  self.root=Path(root);cfg=json.loads((self.root/'config.json').read_text(encoding='utf-8'));self.manager=(self.root/cfg['engine']).resolve()/'code/manager';self.stamp=None
 def refresh(self):
  files=[self.manager/v for v in ('language_foundation_lexicon.json','language_matrix_layers.py','meaning_lexicon.json','lexical_matrix_memory.py')];stamp=tuple(p.stat().st_mtime_ns for p in files)
  if stamp==self.stamp:return
  sys.path.insert(0,str(self.manager))
  try:
   spec=importlib.util.spec_from_file_location('_tsi_shared_matrix_layers',files[1]);module=importlib.util.module_from_spec(spec);spec.loader.exec_module(module)
   self.layers=module.LanguageMatrices(files[0]);self.controller=module.SentenceMatrixController(self.layers)
   from lexical_matrix_memory import LexicalMatrixMemory
   self.meanings=LexicalMatrixMemory()
  finally:sys.path.remove(str(self.manager))
  self.stamp=stamp;self.sha256=hashlib.sha256(files[0].read_bytes()).hexdigest()
 def lookup(self,word):self.refresh();return self.layers.lookup(word)
 def lemmas(self,text):
  return sorted({row['lemma'] for w in re.findall(r'[^\W\d_]+',text) for row in self.morphology().lookup(w) if row.get('known')})
 def stats(self):self.refresh();return dict(self.layers.stats(),shared_dictionary=True,dictionary_sha256=self.sha256,general_morphology={'provider':'Morfeusz/SGJP','cases':['nom','gen','dat','acc','inst','loc','voc'],'syntax_scope':'selected rules in data/polish_grammar_rules.json'})
 def analyze(self,text):
  self.refresh();result=self.controller.analyze(text);result['scope']='Budowa zdania oraz części mowy we wspólnym słowniku TSI.'
  result['morphology_matrix']=self.morphology().matrix(text)
  from meaning_solver import MeaningSolver
  general=MeaningSolver(self.morphology()).analyze(text);result['sentence_case_matrix']=general
  if result['status']!='analyzed' and general['complete'] and general['frames']:
   result['seed_controller']={key:result.get(key) for key in ('status','frames','issues')}
   result.update(status='analyzed',frames=general['frames'],issues=[],constraints={},primary_controller='case_and_agreement_matrices')
  result['meanings']=self.meanings.inspect(text);result['dictionary_sha256']=self.sha256;return result

 def morphology(self):
  if not hasattr(self,'_morphology'):
   from polish_matrices import PolishMatrices
   self._morphology=PolishMatrices(self.root,self)
  return self._morphology
