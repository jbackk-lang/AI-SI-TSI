import copy
import unittest
from test_adapter import packet
from workflow_bridge import guarded_run, preflight


def task():
    return {'schema': 'tsi-workflow-chronoproces/0.1', 'workflow': {'steps': [{'id': 's1', 'effect': 'read_only'}]},
            'model': packet(), 'model_id': 'toy-example', 'model_revision': 'r1'}


class BridgeTests(unittest.TestCase):
    def test_verified_invokes_once(self):
        calls = []
        r = guarded_run(task(), lambda w: calls.append(w) or 'ok')
        self.assertEqual((r['executed'], r['runner_status'], len(calls)), (True, 'RETURNED', 1))
        self.assertEqual(r['result'], 'ok')
    def test_bad_state_blocks(self):
        t = task(); t['model']['bad'] = ['a']; calls = []
        r = guarded_run(t, lambda w: calls.append(w))
        self.assertFalse(r['executed']); self.assertEqual(calls, [])
    def test_nondiagnosing_cycle_blocks(self):
        t = task(); t['model']['transitions']['a']['go'] = ['a']; t['model']['transitions']['b']['go'] = ['b']
        self.assertFalse(guarded_run(t, lambda w: self.fail('runner called'))['executed'])
    def test_invalid_blocks(self):
        t = task(); del t['model']['controller']
        self.assertEqual(preflight(t)['status'], 'UNVERIFIED')
        self.assertFalse(guarded_run(t, lambda w: self.fail('runner called'))['executed'])
    def test_resource_limit_blocks(self):
        self.assertFalse(guarded_run(task(), lambda w: self.fail('runner called'), max_beliefs=1)['executed'])
    def test_model_digest_changes(self):
        a = task(); b = copy.deepcopy(a); b['model']['bad'] = ['d']
        self.assertNotEqual(preflight(a)['model_sha256'], preflight(b)['model_sha256'])
    def test_workflow_digest_changes(self):
        a = task(); b = copy.deepcopy(a); b['workflow']['steps'][0]['id'] = 's2'
        self.assertNotEqual(preflight(a)['workflow_sha256'], preflight(b)['workflow_sha256'])
    def test_missing_revision_blocks(self):
        t = task(); t['model_revision'] = ''
        self.assertEqual(preflight(t)['reason'], 'INVALID_WORKFLOW_CONTRACT')
    def test_runner_exception(self):
        def broken(w): raise RuntimeError('test')
        r = guarded_run(task(), broken)
        self.assertTrue(r['executed']); self.assertEqual(r['runner_status'], 'ERROR')
    def test_unknown_fields_block(self):
        t = task(); t['secret_override'] = True
        self.assertEqual(preflight(t)['status'], 'UNVERIFIED')

if __name__ == '__main__': unittest.main()
