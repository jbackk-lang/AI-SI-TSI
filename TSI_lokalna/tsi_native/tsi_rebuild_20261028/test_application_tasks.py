import tempfile,unittest
from pathlib import Path
from .application_tasks import ApplicationTasks,TaskMemory
from .output_constructor import OutputConstructor

class ApplicationTaskTests(unittest.TestCase):
 def setUp(self):
  self.calls=[];self.constructor=OutputConstructor()
  def executor(operation,params,command):
   self.calls.append((operation,params,command));return dict(result=dict(status='solved',value='VERIFIED_VALUE'),check=dict(passed=True))
  self.tasks=ApplicationTasks(executor=executor)
 def render(self,data,steps):return self.constructor.construct(data,steps)
 def test_one_owner_and_one_execution(self):
  out=self.tasks.reply('Oblicz całkę: x^2',self.render);self.assertEqual(len(self.calls),1);self.assertEqual(out['task_trace']['solver_calls'],1);self.assertTrue(out['verified'])
 def test_structured_request_is_not_reparsed(self):
  def fail(*a):self.fail('Structured request parsed twice')
  self.tasks.planner.plan=fail
  out=self.tasks.reply('',self.render,prepared=dict(operation='integral',params=dict(expression='x^2')))
  self.assertEqual(out['task_trace']['planner_calls'],0);self.assertEqual(len(self.calls),1)
 def test_missing_formula_then_followup(self):
  first=self.tasks.reply('Oblicz całkę',self.render,session='one');self.assertEqual(first['status'],'needs_data');self.assertFalse(self.calls)
  out=self.tasks.reply('X^2',self.render,session='one');self.assertTrue(out['verified']);self.assertEqual(self.calls[0][1]['expression'],'x^2')
 def test_sessions_do_not_share_pending_roles(self):
  self.tasks.reply('Oblicz całkę',self.render,session='one');self.assertIsNone(self.tasks.reply('X^2',self.render,session='two'));self.assertFalse(self.calls)
 def test_negative_command_is_not_executed(self):
  out=self.tasks.reply('Nie obliczaj całki: x^2',self.render);self.assertEqual(out['status'],'needs_instruction');self.assertFalse(self.calls)
 def test_unknown_data_is_not_invented_for_budget(self):
  out=self.tasks.reply('Przygotuj plan oszczędzania na podstawie budżetu.',self.render);self.assertEqual(out['status'],'needs_data');self.assertIn('context',out['missing_roles']);self.assertFalse(self.calls)
 def test_extra_structured_parameters_are_rejected(self):
  with self.assertRaises(ValueError):self.tasks.reply('',self.render,prepared=dict(operation='integral',params=dict(expression='x',command='other operation')))
  self.assertFalse(self.calls)
 def test_solver_verification_failure_is_preserved(self):
  self.tasks.executor=lambda *a:dict(result=dict(value='WRONG'),check=dict(passed=False,reason='rejected'))
  out=self.tasks.reply('Oblicz całkę: x^2',self.render);self.assertEqual(out['status'],'verification_failed');self.assertFalse(out['verified']);self.assertNotIn('WRONG',out['text'])
 def test_decoder_failure_is_not_replaced(self):
  out=self.tasks.reply('Oblicz całkę: x^2',lambda *a,**k:dict(text='BROKEN',status='execution_error'))
  self.assertEqual(out['text'],'BROKEN');self.assertEqual(out['status'],'execution_error');self.assertFalse(out['verified'])
 def test_two_explicit_operations_are_two_distinct_calls(self):
  out=self.tasks.reply('Oblicz pochodną i całkę: x^2',self.render);self.assertTrue(out['verified']);self.assertEqual([c[0] for c in self.calls],['derivative','integral']);self.assertEqual(out['task_trace']['command_owners'],1)
 def test_pending_survives_reloading_memory(self):
  with tempfile.TemporaryDirectory() as folder:
   path=Path(folder)/'tasks.sqlite';a=ApplicationTasks(TaskMemory(path),self.tasks.executor);a.reply('Oblicz całkę',self.render,session='one')
   b=ApplicationTasks(TaskMemory(path),self.tasks.executor);out=b.reply('x^2',self.render,session='one');self.assertTrue(out['verified'])

if __name__=='__main__':unittest.main()
