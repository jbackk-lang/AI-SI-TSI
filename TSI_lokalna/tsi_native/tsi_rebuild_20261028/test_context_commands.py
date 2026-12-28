import unittest
from .agreement import Agreement
from .statement_reader import StatementReader
from .context_reader import ContextReader
from .discourse import Discourse
from .context_commands import ContextCommands

CASES=[
 ('Ola czyta książkę.','Wypisz osoby','Ola.'),
 ('Ola śpi. Ewa czyta książkę.','Wymień osoby','Ola, Ewa.'),
 ('Ola śpi. Ona czyta książkę.','Wypisz czynności','Ola śpi.\nOla czyta książkę.'),
 ('Ola śpi. Ola śpi.','Pokaż czynności','Ola śpi.'),
 ('Ola czyta książkę. Ola nie czyta książki.','Wskaż sprzeczności','Zdania 1 i 2: Ola czyta książkę. / Ola nie czyta książki.'),
 ('Ola czyta książkę. Ewa nie czyta książki.','Pokaż sprzeczności','Brak sprzeczności w odczytanych faktach.'),
 ('Ola czyta książkę. Ola nie czytała książki.','Wskaż sprzeczności','Brak sprzeczności w odczytanych faktach.'),
 ('Ola czyta książkę. Książkę czyta Ola.','Porównaj zdania','Zdania 1 i 2 wyrażają ten sam odczytany fakt.'),
 ('Ola śpi. Ewa śpi. Ola czyta książkę.','Porównaj zdania 1 i 2','Zdanie 1: Ola śpi.\nZdanie 2: Ewa śpi.\nRóżnice: podmiot.'),
]
CONTROLS=[
 ('Ola śpi. Ewa czyta. Ola czyta.','Porównaj zdania','needs_data','select_two_sentences'),
 ('Ola śpi. Ewa czyta.','Porównaj zdania 1 i 3','needs_clarification','invalid_sentence_selection'),
 ('Ola śpi.','Wypisz osoby jutro','needs_grammar_rule','command_extra_condition_not_enabled'),
 ('Ola śpi.','Wypisz osoby 1 i','needs_data','sentence_selector_incomplete'),
 ('Ola śpi.','Porównaj osoby','needs_instruction','command_not_enabled_or_ambiguous'),
 ('Ola śpi.','Wypisz qzxnowe','needs_inflection_data','command_unknown_words'),
 ('Ewa pomaga dziecku.','Wypisz osoby','needs_clarification','entity_person_kind_unknown'),
]
class CommandTests(unittest.TestCase):
 def setUp(self):self.a=Agreement();self.s=StatementReader();self.c=ContextReader();self.d=Discourse();self.cmd=ContextCommands()
 def prepare(self,text,command,**options):
  context=self.c.prepare(text,self.s,self.a);self.assertEqual(context['status'],'prepared',context)
  return self.cmd.prepare(context,command,self.d,self.a,**options)
 def test_complete_operations(self):
  for context,command,expected in CASES:
   with self.subTest(command=command,context=context):
    out=self.prepare(context,command);self.assertEqual(out['status'],'prepared',out);self.assertEqual(out['output'],expected);self.assertTrue(out['all_command_tokens_assigned'])
 def test_missing_and_unsupported_conditions(self):
  for context,command,status,reason in CONTROLS:
   with self.subTest(command=command):
    out=self.prepare(context,command);self.assertEqual((out['status'],out['reason']),(status,reason),out)
 def test_case_and_selector_variants(self):
  self.assertEqual(self.prepare('Ola śpi. Ewa czyta.','porownaj zdania')['status'],'needs_inflection_data')
  out=self.prepare('Ola śpi. Ewa czyta.','Porównaj zdania 1 i 2',sentence_ids=[2,1]);self.assertEqual(out['reason'],'conflicting_sentence_selection')
 def test_rule_matrix_is_protected(self):
  self.cmd.allowed[0,0]=False
  with self.assertRaises(RuntimeError):self.cmd.verify()
if __name__=='__main__':unittest.main()
