from pathlib import Path
import copy,json,tempfile,unittest
from tsi_shared import MatrixCore
from tsi_shared.workflow import WorkflowRunner,checkpoint_lock
from tsi_shared.workflow_checks import DEFAULT_CHECKS


def packet(rhs=2):
    return {'schema':'tsi.task_matrix/1','goal':'math.linear','sources':['synthetic'], 'interpretation':'explicit',
            'slots':{'variables':[{'id':'x','unit':'1'}],
            'relations':[{'coefficients':{'x':7},'rhs':rhs,'unit':'1','source':'given'}]}}


def plan():
    first=packet({'$input':'rhs'});second=packet({'$step':'first.result.values.x.exact'})
    return {'schema':'tsi.workflow/1','goal':'Calculate two dependent exact values',
            'steps':[{'id':'first','request':first,'verify':'linear_exact','effect':'read_only'},
                     {'id':'second','request':second,'verify':'linear_exact','effect':'read_only'}]}


class CountingCore(MatrixCore):
    def __init__(self):super().__init__();self.calls=0;self.break_second=False
    def run(self,request):
        self.calls+=1
        if self.break_second and request['slots']['relations'][0]['rhs']=='2/7':raise RuntimeError('simulated interruption')
        return super().run(request)


class WorkflowTests(unittest.TestCase):
    def setUp(self):
        self.temp=tempfile.TemporaryDirectory();self.addCleanup(self.temp.cleanup)
        self.core=CountingCore();self.runner=WorkflowRunner(self.core,self.temp.name,DEFAULT_CHECKS,engine_revision='test-v1')
    def run_plan(self,**kw):return self.runner.run('task',plan(),{'rhs':2},**kw)
    def test_dependent_exact_steps(self):
        r=self.run_plan();self.assertEqual(r['status'],'completed')
        self.assertEqual(r['records']['second']['response']['result']['values']['x']['exact'],'2/49')
    def test_pause_and_new_instance_resume(self):
        r=self.run_plan(max_steps=1);self.assertEqual(r['status'],'paused');self.assertEqual(self.core.calls,1)
        new=WorkflowRunner(self.core,self.temp.name,DEFAULT_CHECKS,engine_revision='test-v1')
        r=new.run('task',plan(),{'rhs':2});self.assertEqual(r['status'],'completed');self.assertEqual(self.core.calls,2)
    def test_completed_work_not_repeated(self):
        self.run_plan();self.run_plan();self.assertEqual(self.core.calls,2)
    def test_changed_input_recomputes_descendants(self):
        self.run_plan();r=self.runner.run('task',plan(),{'rhs':7})
        self.assertEqual(r['records']['second']['response']['result']['values']['x']['exact'],'1/7')
        self.assertEqual(self.core.calls,4)
    def test_model_revision_recomputes(self):
        self.run_plan();new=WorkflowRunner(self.core,self.temp.name,DEFAULT_CHECKS,engine_revision='test-v2')
        new.run('task',plan(),{'rhs':2});self.assertEqual(self.core.calls,4)
    def test_error_consultation_and_recovery(self):
        self.core.break_second=True;r=self.run_plan()
        self.assertEqual(r['status'],'needs_consultation');self.assertEqual(r['consultation']['completed_steps'],['first'])
        self.assertFalse(r['consultation']['external_provider_connected'])
        self.core.break_second=False;r=self.run_plan()
        self.assertEqual(r['status'],'completed');self.assertEqual(self.core.calls,3)
    def test_missing_data_then_resume(self):
        r=self.runner.run('task',plan(),{})
        self.assertEqual(r['status'],'needs_data');self.assertEqual(self.core.calls,0)
        self.assertEqual(self.run_plan()['status'],'completed')
    def test_silent_plan_change_blocked(self):
        self.run_plan();p=plan();p['goal']='Different goal'
        with self.assertRaises(ValueError):self.runner.run('task',p,{'rhs':2})
    def test_checkpoint_tamper_detected(self):
        self.run_plan();path=Path(self.temp.name)/'task.json';data=json.loads(path.read_text(encoding='utf-8'));data['status']='bad'
        path.write_text(json.dumps(data),encoding='utf-8')
        with self.assertRaises(ValueError):self.run_plan()
    def test_parallel_execution_locked(self):
        with checkpoint_lock(Path(self.temp.name)/'task.json'):
            with self.assertRaises(OSError):self.run_plan()
        self.assertEqual(self.run_plan()['status'],'completed')
    def test_external_effect_rejected(self):
        p=plan();p['steps'][0]['effect']='transfer_money'
        with self.assertRaises(ValueError):self.runner.run('task',p,{'rhs':2})
    def test_verifier_required(self):
        p=plan();p['steps'][0]['verify']='unknown'
        with self.assertRaises(ValueError):self.runner.run('task',p,{'rhs':2})
    def test_invalid_identifier_rejected(self):
        with self.assertRaises(ValueError):self.runner.run('../outside',plan(),{'rhs':2})
    def test_wrong_numeric_result_detected(self):
        class WrongCore(MatrixCore):
            def run(self,request):
                r=super().run(request);r['result']['values']['x']['exact']='99';return r
        runner=WorkflowRunner(WrongCore(),self.temp.name,DEFAULT_CHECKS,engine_revision='fault-injection')
        r=runner.run('wrong',plan(),{'rhs':2});self.assertEqual(r['status'],'needs_consultation')
        self.assertFalse(r['records']['first']['verification']['passed'])
    def test_process_interruption_checkpoint_recovers(self):
        class InterruptedCore(MatrixCore):
            def run(self,request):raise KeyboardInterrupt('simulated process termination')
        runner=WorkflowRunner(InterruptedCore(),self.temp.name,DEFAULT_CHECKS,engine_revision='v1')
        with self.assertRaises(KeyboardInterrupt):runner.run('crash',plan(),{'rhs':2})
        resumed=WorkflowRunner(MatrixCore(),self.temp.name,DEFAULT_CHECKS,engine_revision='v1')
        self.assertEqual(resumed.run('crash',plan(),{'rhs':2})['status'],'completed')
    def test_corrected_data_after_consultation_reverified(self):
        request=packet(2)
        request['slots']['relations'].append({'coefficients':{'x':7},'rhs':{'$input':'second_rhs'},'unit':'1','source':'second-source'})
        p={'schema':'tsi.workflow/1','goal':'Reconcile two input constraints','steps':[
            {'id':'reconcile','request':request,'verify':'linear_exact','effect':'read_only'}]}
        blocked=self.runner.run('reconcile',p,{'second_rhs':3,'source_revision':'v1'})
        self.assertEqual(blocked['status'],'needs_consultation')
        self.assertTrue(blocked['consultation']['source_evidence']['request'])
        fixed=self.runner.run('reconcile',p,{'second_rhs':2,'source_revision':'v2'})
        self.assertEqual(fixed['status'],'completed')
        self.assertEqual(fixed['records']['reconcile']['verification']['residuals'],['0','0'])


if __name__=='__main__':unittest.main()
