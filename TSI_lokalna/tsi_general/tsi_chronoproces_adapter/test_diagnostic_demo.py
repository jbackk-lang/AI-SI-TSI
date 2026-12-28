import unittest
from diagnostic_demo import evaluate, model, task
from workflow_bridge import guarded_run, preflight

class DiagnosticDemoTests(unittest.TestCase):
    def test_expected_outcomes(self):
        rows = evaluate()
        self.assertEqual([x['gate_status'] for x in rows], ['VERIFIED', 'REJECTED', 'REJECTED'])
        self.assertEqual([x['gate_executes'] for x in rows], [True, False, False])
        self.assertEqual([x['simulated_runner_calls'] for x in rows], [1, 0, 0])

    def test_unsafe_reason(self):
        self.assertEqual(preflight(task('unsafe'))['reason'], 'REACHABLE_BAD_STATE')

    def test_non_diagnosing_reason(self):
        self.assertEqual(preflight(task('uninformative'))['reason'], 'NONDIAGNOSING_CYCLE')

    def test_invalid_contract_fail_closed(self):
        t = task('safe')
        t['model']['initial'] = ['unknown_state']
        calls = []
        result = guarded_run(t, lambda w: calls.append(w))
        self.assertFalse(result['executed'])
        self.assertEqual(result['preflight']['status'], 'UNVERIFIED')
        self.assertEqual(calls, [])

    def test_resource_bound_fail_closed(self):
        calls = []
        result = guarded_run(task('safe'), lambda w: calls.append(w), max_beliefs=1)
        self.assertFalse(result['executed'])
        self.assertEqual(result['preflight']['status'], 'UNVERIFIED')
        self.assertEqual(calls, [])

if __name__ == '__main__':
    unittest.main()
