import unittest
from .agreement import Agreement

CASES = [
 ('Ola','czytać',{'tense':'past'},'Ola czytała.'),
 ('Ola','czytać',{'tense':'future'},'Ola będzie czytać.'),
 ('Ola','przeczytać',{'tense':'future'},'Ola przeczyta.'),
 ('Ola','być',{'tense':'future'},'Ola będzie.'),
 ('ja','móc',{'tense':'past','gender':'m1'},'Ja mogłem.'),
 ('ja','móc',{'mood':'conditional','gender':'m1'},'Ja mógłbym.'),
 ('ja','czytać',{'tense':'past','gender':'f'},'Ja czytałam.'),
 ('my','czytać',{'tense':'past','gender':'f'},'My czytałyśmy.'),
 ('wy','czytać',{'tense':'past','gender':'m1'},'Wy czytaliście.'),
 ('dzieci','czytać',{'tense':'past'},'Dzieci czytały.'),
 ('Ola','czytać',{'mood':'conditional'},'Ola czytałaby.'),
 ('my','czytać',{'mood':'conditional','gender':'m1'},'My czytalibyśmy.'),
 ('Ola','czytać',{'tense':'past','negative':True},'Ola nie czytała.'),
 ('Ola','czytać',{'tense':'future','negative':True},'Ola nie będzie czytać.'),
 ({'lemma':'książka','quantity':2},'leżeć',{'tense':'past'},'Dwie książki leżały.'),
 ({'lemma':'książka','quantity':5},'leżeć',{'tense':'past'},'Pięć książek leżało.'),
 ({'lemma':'dziecko','quantity':2},'czytać',{'tense':'past'},'Dwoje dzieci czytało.'),
 (['Ola','Ewa'],'czytać',{'tense':'past'},'Ola i Ewa czytały.'),
]
CONTROLS=[
 ('ja','czytać',{'tense':'past'},'needs_clarification'),
 ('Ola','przeczytać',{},'needs_clarification'),
 ('Ola','czytać',{'gender':'m1','tense':'past'},'needs_clarification'),
 ('Ola','czytać',{'mood':'conditional','tense':'past'},'needs_clarification'),
 ('Ola','czytać',{'mood':'imperative'},'needs_grammar_rule'),
]
class VerbTests(unittest.TestCase):
 def test_paradigms(self):
  a=Agreement()
  for subject,predicate,options,expected in CASES:
   with self.subTest(expected=expected):
    out=a.prepare(dict(subject=subject,predicate=predicate),**options)
    self.assertEqual(out['status'],'prepared',out)
    self.assertEqual(' '.join(out['data'].values())+'.',expected)
 def test_missing_and_conflicting(self):
  a=Agreement()
  for subject,predicate,options,status in CONTROLS:
   out=a.prepare(dict(subject=subject,predicate=predicate),**options)
   self.assertEqual(out['status'],status,out)
 def test_matrix_is_protected(self):
  a=Agreement();a.verb_forms.tense_aspect[0,0]=False
  with self.assertRaises(RuntimeError):a.verify()
if __name__=='__main__':unittest.main()
