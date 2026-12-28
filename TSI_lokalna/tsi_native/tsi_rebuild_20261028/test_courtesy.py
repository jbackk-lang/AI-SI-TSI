import unittest
from .courtesy import reply
class CourtesyTests(unittest.TestCase):
 def test_polish_greeting_thanks_and_farewell(self):
  for text,act in [('Cześć!','greeting'),('Dzien dobry','greeting'),('Dzięki.','thanks'),('Do widzenia!','farewell'),('Dobranoc','farewell')]:
   out=reply(text);self.assertIn(act,out['courtesy_acts']);self.assertEqual(out['answer_language'],'pl')
 def test_english_and_language_preference(self):
  self.assertEqual(reply('Hej','en')['answer'],'Hello! How can I help?')
  self.assertEqual(reply('Thank you','en')['answer'],"You're welcome!")
  self.assertEqual(reply('hello','pl')['answer'],'Cześć! W czym mogę pomóc?')
 def test_combined_complete_acts(self):
  self.assertEqual(reply('Hej, dziękuję!')['courtesy_acts'],['greeting','thanks'])
 def test_abuse_boundary_and_frustration(self):
  self.assertEqual(reply('Ty debilu!')['courtesy_acts'],['boundary'])
  self.assertEqual(reply('kurwa!')['courtesy_acts'],['frustration'])
  self.assertEqual(reply('you idiot','en')['courtesy_acts'],['boundary'])
 def test_quoted_profanity_and_real_tasks_are_not_blocked(self):
  for text in ['Hej, policz 2+2','Kurwa, oblicz dwa plus dwa','Wyjaśnij słowo kurwa','Przetłumacz: idiot','„Ty debilu”','Jaki jest wynik?','Dziękuję, ale zmień termin na jutro','Cześć! Ola czyta książkę.']:
   self.assertIsNone(reply(text),text)
if __name__=='__main__':unittest.main()
