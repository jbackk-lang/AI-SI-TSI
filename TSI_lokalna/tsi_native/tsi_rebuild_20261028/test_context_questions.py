import unittest
from .agreement import Agreement
from .context_reader import ContextReader
from .context_questions import ContextQuestions
from .statement_reader import StatementReader
from .discourse import Discourse

CASES=[
 ('Ola interesuje się książką.','Czym interesuje się Ola?',['książką']),
 ('Ewa interesuje się uczniem.','Kim interesuje się Ewa?',['uczniem']),
 ('Ola czyta książkę.','Kto czyta książkę?',['Ola']),
 ('Książkę czyta Ola.','Kto czyta książkę?',['Ola']),
 ('Ola czyta książkę.','Co czyta Ola?',['książkę']),
 ('Ewa pomaga dziecku.','Komu pomaga Ewa?',['dziecku']),
 ('Dziecku pomaga Ewa.','Kto pomaga dziecku?',['Ewa']),
 ('Ola szuka książki.','Czego szuka Ola?',['książki']),
 ('Ewa widzi Olę.','Kogo widzi Ewa?',['Olę']),
 ('Ola nie czyta książki.','Czego nie czyta Ola?',['książki']),
 ('Ola nie czyta książki.','Kto nie czyta książki?',['Ola']),
 ('Ola śpi. Ona czyta książkę.','Kto czyta książkę?',['Ola']),
 ('Uczeń czyta książkę. On śpi.','Kto śpi?',['uczeń']),
 ('Ola czytała książkę.','Kto czytał książkę?',['Ola']),
 ('Ola kupi książkę.','Co kupi Ola?',['książkę']),
 ('Ola czyta książkę. Ewa czyta książkę.','Kto czyta książkę?',['Ola','Ewa']),
 ('Ola czyta książkę. Ola czyta książkę.','Kto czyta książkę?',['Ola']),
 ('Ola nie czyta książki. Ewa czyta książkę.','Kto czyta książkę?',['Ewa']),
]
CONTROLS=[
 ('Ola interesuje się książką.','Czym interesuje Ola?','needs_clarification','question_reflexive_marker_required'),
 ('Ola czyta książkę.','Co czyta się Ola?','needs_clarification','question_unexpected_reflexive_marker'),
 ('Ola czyta książkę.','Komu pomaga Ola?','needs_data','no_matching_context_fact'),
 ('Ola czyta książkę.','Kto nie czyta książki?','needs_data','no_matching_context_fact'),
 ('Ola czytała książkę.','Kto czyta książkę?','needs_data','no_matching_context_fact'),
 ('Ola czyta książkę. Ola nie czyta książki.','Kto czyta książkę?','needs_clarification','contradictory_context_facts'),
 ('Ola czyta książkę. Ola nie czyta książki.','Co czyta Ola?','needs_clarification','contradictory_context_facts'),
 ('Ola czyta książkę.','Co czyta Ola jutro?','needs_grammar_rule','question_modifier_scope_not_enabled'),
 ('Ola czyta książkę.','Co qzxnowe Ola?','needs_inflection_data','question_unknown_words'),
 ('Ola czyta książkę.','Kto nie Ola czyta?','needs_clarification','question_negation_scope_required'),
 ('Książka leży.','Kto leży?','needs_clarification','person_meaning_not_confirmed'),
 ('Ola czyta książkę.','Dlaczego czyta Ola?','needs_grammar_rule','question_word_not_enabled'),
 ('Ewa widzi Olę. Ona czyta.','Kto czyta?','needs_clarification','reference_ambiguous'),
]
class QuestionTests(unittest.TestCase):
 def setUp(self):self.a=Agreement();self.s=StatementReader();self.c=ContextReader();self.q=ContextQuestions();self.d=Discourse()
 def prepare(self,context,question):
  context=self.c.prepare(context,self.s,self.a)
  self.assertEqual(context['status'],'prepared',context)
  return self.q.prepare(context,question,self.d,self.a)
 def test_answers_and_provenance(self):
  for context,question,answers in CASES:
   with self.subTest(question=question,context=context):
    out=self.prepare(context,question);self.assertEqual(out['status'],'prepared',out)
    self.assertEqual(out['answers'],answers)
    self.assertTrue(out['evidence']);self.assertTrue(out['question_all_tokens_assigned'])
 def test_no_invention_or_dropped_condition(self):
  for context,question,status,reason in CONTROLS:
   with self.subTest(question=question,context=context):
    out=self.prepare(context,question);self.assertEqual((out['status'],out['reason']),(status,reason),out)
    self.assertEqual(out['text'],'')
 def test_matrices_and_rule_definitions_are_protected(self):
  self.q.case_match[0,3]=True
  with self.assertRaises(RuntimeError):self.q.verify()
 def test_no_context_carryover(self):
  self.prepare('Ola czyta książkę.','Kto czyta książkę?')
  out=self.prepare('Ewa śpi.','Kto czyta książkę?')
  self.assertEqual(out['status'],'needs_data')
if __name__=='__main__':unittest.main()
