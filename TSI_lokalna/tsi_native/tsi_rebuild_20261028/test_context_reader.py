import unittest
from .context_reader import ContextReader
from .statement_reader import StatementReader
from .agreement import Agreement
from .discourse import Discourse

CASES=[
 ('Ola śpi. Ona czyta.','Ola śpi. Ona czyta.'),
 ('Ola śpi. Ona czytała.','Ola śpi. Ona czytała.'),
 ('Uczeń czyta książkę. On śpi.','Uczeń czyta książkę. On śpi.'),
 ('Książkę czyta uczeń. On śpi.','Uczeń czyta książkę. On śpi.'),
 ('Ewa śpi. Ona nie czyta książki.','Ewa śpi. Ona nie czyta książki.'),
 ('Ola śpi. Ewa czyta książkę.','Ola śpi. Ewa czyta książkę.'),
]
class ContextTests(unittest.TestCase):
 def setUp(self):self.c=ContextReader();self.s=StatementReader();self.a=Agreement();self.d=Discourse()
 def prepare(self,text):
  out=self.c.prepare(text,self.s,self.a)
  return self.d.prepare(out['clauses'],out['entities'],self.a) if out['status']=='prepared' else out
 def test_roles_and_references_without_manual_labels(self):
  for text,expected in CASES:
   with self.subTest(text=text):
    out=self.prepare(text);self.assertEqual(out['status'],'prepared',out)
    self.assertEqual('. '.join(' '.join(c['data'].values()) for c in out['clauses'])+'.',expected)
 def test_ambiguity_and_missing_context(self):
  self.assertEqual(self.prepare('Ewa widzi Olę. Ona czyta.')['reason'],'reference_ambiguous')
  self.assertEqual(self.prepare('Ona czyta.')['reason'],'reference_missing')
  self.assertEqual(self.prepare('Ola czyta książkę. Ona śpi.')['reason'],'reference_ambiguous')
 def test_no_context_leak(self):
  self.prepare('Ola śpi. Ona czyta.')
  self.assertEqual(self.prepare('Ona czyta.')['reason'],'reference_missing')
 def test_no_punctuation_or_unknown_words_lost(self):
  for text in ['.Ola śpi.','Ola śpi.. Ewa czyta.','Ola śpi!','Ola śpi. Ewa qzxnowe.']:
   self.assertNotEqual(self.prepare(text)['status'],'prepared')
if __name__=='__main__':unittest.main()
