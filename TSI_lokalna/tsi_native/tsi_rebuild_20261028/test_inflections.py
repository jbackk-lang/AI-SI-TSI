import unittest
from .inflections import InflectionLexicon


class InflectionTests(unittest.TestCase):
    def setUp(self):self.lexicon=InflectionLexicon()
    def test_verb_person_and_tense(self):
        self.assertEqual(self.lexicon.select('czytać',pos='fin',number='sg',person=3,tense='present')['form'],'czyta')
        self.assertEqual(self.lexicon.select('czytać',pos='fin',number='pl',person=3,tense='present')['form'],'czytają')
    def test_case_and_name(self):
        self.assertEqual(self.lexicon.select('książka',pos='subst',number='sg',case='acc')['form'],'książkę')
        self.assertEqual(self.lexicon.select('Ola',pos='subst',number='sg',case='nom')['form'],'Ola')
    def test_ambiguity_and_missing_are_preserved(self):
        self.assertEqual(self.lexicon.select('książka',pos='subst')['status'],'ambiguous')
        self.assertEqual(self.lexicon.select('qzxvnieistniejący')['status'],'not_found')
        with self.assertRaises(ValueError):self.lexicon.select('książka',invented='acc')
    def test_reverse_lookup_and_homographs(self):
        self.assertTrue(any(r['lemma']=='czytać' for r in self.lexicon.analyse('czyta')))
        self.assertGreater(len({r['lexeme'] for r in self.lexicon.lookup('zamek')}),1)
