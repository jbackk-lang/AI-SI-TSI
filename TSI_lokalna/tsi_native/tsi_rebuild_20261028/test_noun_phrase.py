import unittest
from .agreement import Agreement


class NounPhraseTests(unittest.TestCase):
    def setUp(self):self.grammar=Agreement()
    def prepare(self,verb='czytać',**options):
        return self.grammar.prepare({'subject':'Ola','predicate':verb,'object':{'lemma':'książka','adjectives':['nowy']}},**options)
    def test_feminine_accusative(self):
        self.assertEqual(self.prepare()['data']['object'],'nową książkę')
    def test_negation_changes_both_noun_and_adjective(self):
        self.assertEqual(self.prepare(negative=True)['data']['object'],'nowej książki')
    def test_plural_and_government(self):
        self.assertEqual(self.prepare(object_number='pl')['data']['object'],'nowe książki')
        self.assertEqual(self.prepare(verb='szukać',object_number='pl')['data']['object'],'nowych książek')
    def test_unknown_adjective_is_reported(self):
        out=self.grammar.prepare({'subject':'Ola','predicate':'czytać','object':{'lemma':'książka','adjectives':['Qzxnowy']}})
        self.assertEqual(out['status'],'needs_inflection_data')
        self.assertEqual(out['field'],'object.adjectives')

    def quantity(self,value,lemma='książka',verb='czytać',**options):
        return self.grammar.prepare({'subject':'Ola','predicate':verb,'object':{'lemma':lemma,'adjectives':['nowy'],'quantity':value}},**options)

    def test_quantity_changes_noun_and_modifier_case(self):
        expected={0:'zero nowych książek',1:'jedną nową książkę',2:'dwie nowe książki',3:'trzy nowe książki',4:'cztery nowe książki',5:'pięć nowych książek',10:'dziesięć nowych książek'}
        for quantity,phrase in expected.items():
            out=self.quantity(quantity)
            self.assertEqual(out['status'],'prepared',out)
            self.assertEqual(out['data']['object'],phrase)

    def test_negation_declines_the_numeral_too(self):
        self.assertEqual(self.quantity(2,negative=True)['data']['object'],'dwóch nowych książek')
        self.assertEqual(self.quantity(5,negative=True)['data']['object'],'pięciu nowych książek')

    def test_oblique_case_personal_gender_and_collectives(self):
        self.assertIn(self.quantity(2,lemma='lekarka',verb='pomagać')['data']['object'],['dwom nowym lekarkom','dwóm nowym lekarkom','dwu nowym lekarkom'])
        self.assertEqual(self.quantity(2,lemma='lekarz',verb='widzieć')['data']['object'],'dwóch nowych lekarzy')
        self.assertEqual(self.quantity(2,lemma='dziecko',verb='widzieć')['data']['object'],'dwoje nowych dzieci')

    def test_quantity_scope_and_conflicts_are_explicit(self):
        self.assertEqual(self.quantity(11)['status'],'needs_grammar_rule')
        self.assertEqual(self.quantity(-1)['status'],'needs_clarification')
        self.assertEqual(self.quantity(2,object_number='sg')['reason'],'number_conflicts_with_quantity')

    def test_quantified_subject_controls_verb_agreement(self):
        for quantity,subject,verb in [(2,'Dwie nowe książki','leżą'),(5,'Pięć nowych książek','leży')]:
            out=self.grammar.prepare({'subject':{'lemma':'książka','adjectives':['nowy'],'quantity':quantity},'predicate':'leżeć'})
            self.assertEqual(out['status'],'prepared',out)
            self.assertEqual(out['data'],dict(subject=subject,predicate=verb))
        out=self.grammar.prepare({'subject':{'lemma':'dziecko','adjectives':['mały'],'quantity':2},'predicate':'czytać'})
        self.assertEqual(out['data'],dict(subject='Dwoje małych dzieci',predicate='czyta'))
