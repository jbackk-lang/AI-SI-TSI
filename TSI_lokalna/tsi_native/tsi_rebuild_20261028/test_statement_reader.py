import unittest
from .statement_reader import StatementReader
from .agreement import Agreement

CASES=[
 ('Ola interesuje się książką.','Ola interesuje się książką.'),
 ('Książką interesuje się Ola.','Ola interesuje się książką.'),
 ('Ola czyta książkę.','Ola czyta książkę.'),
 ('Książkę czyta Ola.','Ola czyta książkę.'),
 ('Czyta Ola książkę.','Ola czyta książkę.'),
 ('Książkę Ola czyta.','Ola czyta książkę.'),
 ('Ola nie czyta książki.','Ola nie czyta książki.'),
 ('Książki nie czyta Ola.','Ola nie czyta książki.'),
 ('Ewa pomaga dziecku.','Ewa pomaga dziecku.'),
 ('Dziecku pomaga Ewa.','Ewa pomaga dziecku.'),
 ('Nową książkę czyta Ola.','Ola czyta nową książkę.'),
 ('Nowe książki czyta Ola.','Ola czyta nowe książki.'),
 ('Małe dzieci czytają książkę.','Małe dzieci czytają książkę.'),
 ('Ola kupi książkę.','Ola kupi książkę.'),
 ('Ola czytała książkę.','Ola czytała książkę.'),
 ('Ja czytam książkę.','Ja czytam książkę.'),
 ('My czytamy książki.','My czytamy książki.'),
 ('Ewa widzi Olę.','Ewa widzi Olę.'),
 ('Olę widzi Ewa.','Ewa widzi Olę.'),
 ('Ola szuka książki.','Ola szuka książki.'),
 ('Książki szuka Ola.','Ola szuka książki.'),
 ('Ola śpi.','Ola śpi.'),
]
CONTROLS=[
 ('Ola interesuje książką.','needs_clarification','reflexive_marker_required'),
 ('Ola czyta się książkę.','needs_clarification','unexpected_reflexive_marker'),
 ('Dziecko widzi zwierzę.','needs_clarification','multiple_role_interpretations'),
 ('Ola czyta książkę jutro.','needs_clarification','no_complete_role_assignment'),
 ('Ola książkę czytają.','needs_clarification','no_complete_role_assignment'),
 ('Ola je jabłko.','needs_grammar_rule','unknown_verb_government'),
 ('Nie Ola czyta książkę.','needs_clarification','negation_scope_required'),
 ('Ola czyta qzxnowe.','needs_inflection_data','unknown_words'),
 ('Kto czyta książkę?','needs_grammar_rule','punctuation_or_symbol_not_enabled'),
 ('Ola czyta, Ewa pisze.','needs_grammar_rule','punctuation_or_symbol_not_enabled'),
]
class StatementTests(unittest.TestCase):
 def setUp(self):self.reader=StatementReader();self.grammar=Agreement()
 def test_complete_role_assignments(self):
  for text,expected in CASES:
   with self.subTest(text=text):
    out=self.reader.read(text,self.grammar)
    self.assertEqual(out['status'],'read',out)
    self.assertEqual(' '.join(out['data'].values())+'.',expected)
    assigned=[t for spans in out['spans'].values() for t in spans]
    self.assertEqual(sorted(t['start'] for t in assigned),[t['start'] for t in out['tokens']])
    for token in assigned:self.assertEqual(text[token['start']:token['end']],token['text'])
 def test_no_skipping_or_guessing(self):
  for text,status,reason in CONTROLS:
   with self.subTest(text=text):
    out=self.reader.read(text,self.grammar);self.assertEqual((out['status'],out['reason']),(status,reason),out)
    self.assertEqual(out['text'],'')
 def test_matrix_is_protected(self):
  self.reader.subject_case[3]=True
  with self.assertRaises(RuntimeError):self.reader.read('Ola śpi.',self.grammar)
if __name__=='__main__':unittest.main()
