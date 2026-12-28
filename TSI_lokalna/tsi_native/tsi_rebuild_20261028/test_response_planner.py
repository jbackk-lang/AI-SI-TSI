import unittest
from .response_planner import ResponsePlanner
from .output_constructor import OutputConstructor


class PlannerTests(unittest.TestCase):
    def test_own_plan_from_roles_not_input_order(self):
        planner=ResponsePlanner()
        data={'object':'książkę','subject':'Ola','predicate':'czyta'}
        plan=planner.build(data)
        self.assertEqual(plan['status'],'planned')
        self.assertEqual(plan['clauses'][0]['fields'],['subject','predicate','object'])
        self.assertEqual(OutputConstructor().construct(data,plan['steps'])['text'],'Ola czyta książkę.')
        changed=planner.build({**data,'subject':'Adam'})
        self.assertNotEqual(changed['plan_id'],plan['plan_id'])

    def test_complex_clauses_with_supplied_relation(self):
        data={'reason_verb':'pada','main_object':'parasol','main_subject':'Ola','main_verb':'bierze','reason_subject':'deszcz'}
        instructions={'roles':{'main_subject':'subject','main_verb':'predicate','main_object':'object','reason_subject':'subject','reason_verb':'predicate'},
            'groups':[{'fields':['main_object','main_verb','main_subject']},{'fields':['reason_verb','reason_subject'],'connector':', ponieważ '}]}
        plan=ResponsePlanner().build(data,instructions)
        self.assertEqual(plan['status'],'planned')
        self.assertEqual(OutputConstructor().construct(data,plan['steps'])['text'],'Ola bierze parasol, ponieważ deszcz pada.')

    def test_missing_ambiguous_and_contradictory_are_not_guessed(self):
        planner=ResponsePlanner()
        self.assertEqual(planner.build({'coś':'a'})['status'],'needs_instruction')
        self.assertEqual(planner.build({'subject':'Ola','predicate':''})['missing_fields'],['predicate'])
        cyclic=planner.build({'subject':'Ola','predicate':'czyta'},{'before':[['predicate','subject']]})
        self.assertEqual(cyclic['reason'],'contradictory_dependencies')
        ambiguous=planner.build({'a':'Ola','b':'Adam','predicate':'czytają'},{'roles':{'a':'subject','b':'subject'}})
        self.assertEqual(ambiguous['ambiguous_roles'],['subject'])
        incomplete=planner.build({'subject':'Ola'})
        self.assertEqual(incomplete['missing_roles'],['predicate'])

    def test_protected_rules_and_per_request_plans(self):
        planner=ResponsePlanner();first=planner.build({'subject':'Ola','predicate':'czyta'})
        planner.build({'subject':'Jan','predicate':'pisze'})
        self.assertEqual(first['clauses'][0]['fields'],['subject','predicate'])
        planner.role_before[1,0]=True
        with self.assertRaises(RuntimeError):planner.build({'subject':'Ola','predicate':'czyta'})
