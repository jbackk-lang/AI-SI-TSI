import unittest
from .agreement import Agreement
from .discourse import Discourse

ENTITIES={'ola':{'form':'Ola'},'ewa':{'form':'Ewa'},'kot':{'form':'kot','gender':'m2'}}
def mention(entity,verb='spać',**extra):return dict(data=dict(subject={'entity':entity},predicate=verb,**extra))
def reference(pronoun='ona',referent=None,**extra):
 ref=dict(pronoun=pronoun)
 if referent:ref['referent']=referent
 return dict(data=dict(subject=ref,predicate='czytać',**extra))
class DiscourseTests(unittest.TestCase):
 def setUp(self):self.d=Discourse();self.a=Agreement()
 def prepare(self,clauses,entities=None):return self.d.prepare(clauses,ENTITIES if entities is None else entities,self.a)
 def test_unique_reference_and_unused_entity(self):
  out=self.prepare([mention('ola'),reference()]);self.assertEqual(out['status'],'prepared',out)
  self.assertEqual(out['bindings'][0]['referent'],'ola')
  self.assertEqual(out['clauses'][1]['data']['subject'],'Ona')
 def test_object_is_also_candidate(self):
  out=self.prepare([mention('ola','widzieć',object={'entity':'ewa'}),reference()])
  self.assertEqual(out['reason'],'reference_ambiguous');self.assertEqual(out['candidates'],['ola','ewa'])
 def test_explicit_choice_is_checked(self):
  out=self.prepare([mention('ola','widzieć',object={'entity':'ewa'}),reference(referent='ewa')])
  self.assertEqual(out['bindings'][0]['referent'],'ewa')
  bad=self.prepare([mention('ola'),reference('on',referent='ola')]);self.assertEqual(bad['status'],'needs_clarification')
 def test_no_context_leak_or_future_antecedent(self):
  self.prepare([mention('ola'),reference()])
  self.assertEqual(self.prepare([reference()])['reason'],'reference_missing')
  self.assertEqual(self.prepare([reference(),mention('ola')])['reason'],'reference_missing')
 def test_clause_connector_and_past_agreement(self):
  ref=reference();ref.update(connector=', ponieważ ',options={'tense':'past'})
  out=self.prepare([mention('ola'),ref]);self.assertEqual(out['clauses'][1]['data'],{'subject':'ona','predicate':'czytała'})
 def test_subject_gender_distinguishes_candidates(self):
  out=self.prepare([mention('ola','widzieć',object={'entity':'kot'}),reference('on')])
  self.assertEqual(out['bindings'][0]['referent'],'kot')
 def test_unknown_entities_and_unsupported_role(self):
  self.assertEqual(self.prepare([mention('missing')])['reason'],'unknown_entity')
  out=self.prepare([mention('ola','widzieć',object={'pronoun':'ją'})]);self.assertEqual(out['status'],'needs_grammar_rule')
 def test_matrix_protection(self):
  self.d.gender_match[0,1]=True
  with self.assertRaises(RuntimeError):self.prepare([mention('ola')])
if __name__=='__main__':unittest.main()
