import copy
import unittest
from action_binding import bound_preflight, simulated_bound_run
from diagnostic_demo import task

BINDING = {'schema': 'tsi-chronoproces-action-binding/0.1', 'workflow_action': 'inspect',
           'model_action': 'inspect', 'effect': 'read_only'}

class BindingTests(unittest.TestCase):
    def test_safe(self):
        result = simulated_bound_run(task('safe'), BINDING)
        self.assertTrue(result['simulated_admission'])
        self.assertFalse(result['executed'])
        self.assertEqual(result['preflight']['status'], 'VERIFIED')
    def test_unsafe(self):
        self.assertFalse(simulated_bound_run(task('unsafe'), BINDING)['simulated_admission'])
    def test_uninformative(self):
        self.assertFalse(simulated_bound_run(task('uninformative'), BINDING)['simulated_admission'])
    def test_action_mismatch(self):
        b = dict(BINDING, workflow_action='other')
        self.assertEqual(bound_preflight(task('safe'), b)['status'], 'UNVERIFIED')
    def test_model_action_mismatch(self):
        b = dict(BINDING, model_action='other')
        self.assertEqual(bound_preflight(task('safe'), b)['status'], 'UNVERIFIED')
    def test_side_effects(self):
        t = task('safe'); t['workflow']['steps'][0]['effects'] = 'write'
        self.assertEqual(bound_preflight(t, BINDING)['status'], 'UNVERIFIED')
    def test_multistep(self):
        t = task('safe'); t['workflow']['steps'].append(copy.deepcopy(t['workflow']['steps'][0]))
        self.assertEqual(bound_preflight(t, BINDING)['status'], 'UNVERIFIED')
    def test_unknown_step_fields(self):
        t = task('safe'); t['workflow']['steps'][0]['verifier'] = 'pretend'
        self.assertEqual(bound_preflight(t, BINDING)['status'], 'UNVERIFIED')
    def test_unknown_binding_fields(self):
        b = dict(BINDING, trusted=True)
        self.assertEqual(bound_preflight(task('safe'), b)['status'], 'UNVERIFIED')
    def test_binding_digest(self):
        a = bound_preflight(task('safe'), BINDING)
        self.assertEqual(len(a['binding_sha256']), 64)
        self.assertEqual(a['execution_scope'], 'SIMULATION_ONLY')

if __name__ == '__main__': unittest.main()
