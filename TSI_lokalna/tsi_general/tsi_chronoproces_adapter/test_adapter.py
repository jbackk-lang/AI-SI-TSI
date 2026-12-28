import copy
import unittest
from adapter import verify


def packet():
    return {'schema':'tsi-chronoproces/0.1', 'states':['a','b','c','d'],
      'actions':['go'], 'observations':['unknown','seen_a','seen_b'],
      'initial':['a','b'], 'bad':[],
      'labels':{'a':'A','b':'B','c':'A','d':'B'},
      'observation_map':{'a':'unknown','b':'unknown','c':'seen_a','d':'seen_b'},
      'transitions':{'a':{'go':['c']},'b':{'go':['d']},'c':{'go':['c']},'d':{'go':['d']}},
      'controller':{'memory':['m'], 'initial_memory':'m',
       'action':{'m':{'unknown':'go','seen_a':'go','seen_b':'go'}},
       'update':{'m':{'unknown':'m','seen_a':'m','seen_b':'m'}}}}

class AdapterTests(unittest.TestCase):
    def test_safe_diagnosis(self):
        self.assertEqual(verify(packet())['status'],'VERIFIED')
    def test_bad_state(self):
        p=packet();p['bad']=['d']
        r=verify(p);self.assertEqual((r['status'],r['reason']),('REJECTED','REACHABLE_BAD_STATE'))
        self.assertTrue(r['witness'])
    def test_nondiagnosing_cycle(self):
        p=packet();p['transitions']['a']['go']=['a'];p['transitions']['b']['go']=['b']
        r=verify(p);self.assertEqual((r['status'],r['reason']),('REJECTED','NONDIAGNOSING_CYCLE'))
        self.assertTrue(r['cycle'])
    def test_invalid_contract(self):
        p=packet();del p['transitions']['a']['go']
        self.assertEqual(verify(p)['status'],'UNVERIFIED')
    def test_bad_initial(self):
        p=packet();p['bad']=['a']
        self.assertEqual(verify(p)['reason'],'REACHABLE_BAD_STATE')
    def test_missing_policy(self):
        p=packet();del p['controller']['action']['m']['unknown']
        self.assertEqual(verify(p)['reason'],'INVALID_CONTRACT')
    def test_bound(self):
        self.assertEqual(verify(packet(),max_beliefs=1)['status'],'UNVERIFIED')
    def test_initial_observation_partition(self):
        p=packet();p['observation_map']['a']='seen_a';p['observation_map']['b']='seen_b'
        self.assertEqual(verify(p)['status'],'VERIFIED')
    def test_no_actions(self):
        p=packet();p['actions']=[]
        self.assertEqual(verify(p)['status'],'UNVERIFIED')

if __name__=='__main__': unittest.main()
