import copy
import unittest
from tsi_shared import MatrixCore


def packet(slots, goal='math.linear'):
    return {'schema': 'tsi.task_matrix/1', 'goal': goal, 'slots': slots,
            'sources': ['synthetic-test'], 'interpretation': 'explicit'}


def system(rows=None, units=('1', '1')):
    return {'variables': [{'id': 'x', 'unit': units[0]}, {'id': 'y', 'unit': units[1]}],
            'relations': rows or [
                {'coefficients': {'x': 1, 'y': 1}, 'rhs': 13, 'unit': units[0], 'source': 'sum'},
                {'coefficients': {'x': 1, 'y': -1}, 'rhs': 3, 'unit': units[0], 'source': 'difference'}]}


class CoreTests(unittest.TestCase):
    def setUp(self): self.core = MatrixCore()
    def result(self, slots): return self.core.run(packet(slots))['result']
    def test_sum_difference(self):
        r = self.result(system())
        self.assertEqual((r['values']['x']['exact'], r['values']['y']['exact']), ('8', '5'))
        self.assertEqual(r['residuals'], ['0', '0'])
    def test_exact_long_fraction(self):
        r = self.result({'variables': [{'id': 'x', 'unit': '1'}], 'relations': [
            {'coefficients': {'x': 7}, 'rhs': 2, 'unit': '1', 'source': 'fraction'}]})
        self.assertEqual(r['values']['x']['exact'], '2/7')
    def test_exact_decimals(self):
        data = system(); data['relations'][0]['rhs'] = '0.3'; data['relations'][1]['rhs'] = '0.1'
        self.assertEqual(self.result(data)['values']['x']['exact'], '1/5')
    def test_budget_balance(self):
        data = {'variables': [{'id': 'remaining', 'unit': 'PLN'}], 'relations': [
            {'coefficients': {'remaining': 1}, 'rhs': '1240.27', 'unit': 'PLN', 'source': 'synthetic balance after costs'}]}
        self.assertEqual(self.result(data)['values']['remaining']['exact'], '124027/100')
    def test_contradiction(self):
        data=system(); data['relations'].append({'coefficients': {'x': 1, 'y': 1}, 'rhs': 14, 'unit': '1', 'source': 'conflict'})
        self.assertEqual(self.result(data)['state'], 'F')
    def test_underdetermined(self):
        data=system(); data['relations'].pop()
        self.assertEqual(self.result(data)['state'], 'U')
    def test_units(self):
        with self.assertRaises(ValueError): self.result(system(units=('m', 's')))
    def test_duplicate_variables(self):
        data=system(); data['variables'][1]['id']='x'
        with self.assertRaises(ValueError): self.result(data)
    def test_unknown_reference(self):
        data=system(); data['relations'][0]['coefficients']['z']=1
        with self.assertRaises(ValueError): self.result(data)
    def test_source_required(self):
        p=packet(system());p['sources']=[]
        with self.assertRaises(ValueError):self.core.run(p)
    def test_relation_source_required(self):
        data=system();data['relations'][0]['source']=''
        with self.assertRaises(ValueError):self.result(data)
    def test_reject_float(self):
        data=system();data['relations'][0]['rhs']=.3
        with self.assertRaises(ValueError):self.result(data)
    def test_reject_boolean(self):
        data=system();data['relations'][0]['rhs']=True
        with self.assertRaises(ValueError):self.result(data)
    def test_reject_code(self):
        data=system();data['relations'][0]['rhs']="__import__('os')"
        with self.assertRaises(ValueError):self.result(data)
    def test_missing_roles(self):
        self.assertEqual(self.core.run(packet({}))['missing_roles'], ['variables', 'relations'])
    def test_uncertain_reader(self):
        p=packet(system());p['interpretation']='model_proposal'
        self.assertEqual(self.core.run(p)['status'], 'needs_confirmation')
    def test_no_unknown_task_dispatch(self):
        self.assertEqual(self.core.run(packet({}, 'shell.run'))['status'], 'unsupported')
    def test_absent_adapter(self):
        self.assertEqual(self.core.run(packet({'values': [1]}, 'signal.analyze'))['status'], 'adapter_unavailable')
    def test_requirement_matrix(self):
        c=self.core.capabilities();i=c['tasks'].index('signal.analyze')
        self.assertEqual(c['required_role_matrix'][i][c['columns'].index('values')], 1)
    def test_input_not_mutated(self):
        p=packet(system());before=copy.deepcopy(p);self.core.run(p);self.assertEqual(p,before)
    def test_specialist_hypothesis_is_not_truth(self):
        c=MatrixCore({'signal.analyze': lambda slots: {'status':'signal_analysis','state':'pattern_candidate'}})
        r=c.run(packet({'values':[1]},'signal.analyze'))
        self.assertEqual(r['state'],'U')
        self.assertEqual(r['result']['state'],'pattern_candidate')


if __name__ == '__main__': unittest.main()
