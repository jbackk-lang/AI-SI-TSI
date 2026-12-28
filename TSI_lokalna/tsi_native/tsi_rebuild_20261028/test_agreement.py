import unittest
from .agreement import Agreement


class AgreementTests(unittest.TestCase):
    def setUp(self):self.grammar=Agreement()
    def prepare(self,subject='Ola',verb='czytać',obj='książka',**options):
        data=dict(subject=subject,predicate=verb)
        if obj is not None:data['object']=obj
        return self.grammar.prepare(data,**options)
    def test_automatic_case_and_agreement(self):
        out=self.prepare()
        self.assertEqual(out['status'],'prepared')
        self.assertEqual(out['data'],dict(subject='Ola',predicate='czyta',object='książkę'))
        self.assertEqual(out['agreement']['person'],3)
    def test_pronouns_and_plural(self):
        for subject,verb in [('ja','czytam'),('ty','czytasz'),('my','czytamy'),('wy','czytacie'),('dzieci','czytają')]:
            out=self.prepare(subject)
            self.assertEqual(out['status'],'prepared',out)
            self.assertEqual(out['data']['predicate'],verb)
    def test_coordination_merges_person_and_number(self):
        out=self.prepare(['Ola','Jan'])
        self.assertEqual(out['data']['predicate'],'czytają')
        self.assertEqual(out['data']['subject'],'Ola i Jan')
        self.assertEqual(self.prepare(['ja','Ola'])['data']['predicate'],'czytamy')
    def test_government_is_not_always_accusative(self):
        self.assertEqual(self.prepare(verb='szukać')['data']['object'],'książki')
        self.assertEqual(self.prepare(verb='pomagać',obj='dziecko')['data']['object'],'dziecku')
        self.assertEqual(self.prepare(verb='pomagać',obj='Jan')['status'],'needs_clarification')
    def test_negation_changes_only_direct_accusative(self):
        out=self.prepare(negative=True)
        self.assertEqual(out['data']['predicate'],'nie czyta')
        self.assertEqual(out['data']['object'],'książki')
        self.assertEqual(self.prepare(verb='pomagać',obj='dziecko',negative=True)['object_case'],'dat')
        self.assertEqual(self.prepare(verb='szukać',obj='książki')['data']['object'],'książki')
    def test_unknown_and_conflicting_data_are_not_guessed(self):
        self.assertEqual(self.prepare(subject='Qzxnowe')['status'],'needs_inflection_data')
        self.assertEqual(self.prepare(person=2)['reason'],'person_conflicts_with_subject')
        self.assertEqual(self.prepare(tense='unknown')['reason'],'tense_not_enabled')
        out=self.prepare(verb='jeść',obj='jabłko')
        self.assertEqual(out['status'],'needs_grammar_rule')
        explicit=self.prepare(verb='jeść',obj='jabłko',object_case='acc')
        self.assertEqual(explicit['data']['predicate'],'je')
    def test_absent_object_is_not_fabricated(self):
        out=self.prepare(verb='spać',obj=None)
        self.assertEqual(out['data'],dict(subject='Ola',predicate='śpi'))
    def test_protected_matrices_cannot_drift(self):
        self.grammar.negation[3,1]=0
        with self.assertRaises(RuntimeError):self.prepare()
    def test_definitions_cannot_change_behind_the_matrices(self):
        self.grammar.rules['valency']['czytać']['reflexive']=True
        with self.assertRaises(RuntimeError):self.prepare()
    def test_conflicting_requested_case_is_reported(self):
        self.assertEqual(self.prepare(object_case='dat')['reason'],'requested_case_conflicts_with_selected_frame')
        self.assertEqual(self.prepare(object_case='gen',negative=True)['data']['object'],'książki')


if __name__=='__main__':unittest.main()
