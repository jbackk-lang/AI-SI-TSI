"""Text -> input/output matrices -> explicit plan -> verified local execution."""
from pathlib import Path
import json,hashlib
from decimal import Decimal
from .core import MatrixCore

NAMES={
'derivative':('Pochodna','Derivative'),'integral':('Funkcja pierwotna','Antiderivative'),
'definite':('Całka oznaczona','Definite integral'),'equation':('Rozwiązania','Solutions'),
'determinant':('Wyznacznik','Determinant'),'inverse':('Macierz odwrotna','Inverse matrix'),
'verify_inverse':('Sprawdzenie odwrotności','Inverse verification')}

class TaskService:
 def __init__(self,application,core=None,store=None):
  self.application=Path(application);self.core=core or MatrixCore();self.pending=None
  if store is not None:
   from .pending_task import PendingTask
   self.pending=PendingTask(store)
 def reply(self,text,context=None,session='local',language='pl'):
  from .pending_task import inline_expression
  continuation=None
  if self.pending:text,context,continuation=self.pending.bind(session,text,context)
  if continuation=='cancelled':return dict(status='cancelled',answer='Task cancelled.' if language=='en' else 'Zadanie anulowane.',task_kind='language_solver_bridge')
  result=self._reply_once(text,context,session,language)
  if result and result.get('planning',{}).get('status')=='needs_data' and 'expression' in result['planning'].get('missing_roles',[]):
   value=inline_expression(text)
   if value is not None:
    context={**result['planning'].get('inputs',{}),**(context or {}),'expression':value}
    result=self._reply_once(text,context,session,language)
  if result and self.pending:self.pending.remember(session,text,result)
  if result and continuation:result['task_continuation']=continuation
  return result
 def _reply_once(self,text,context=None,session='local',language='pl'):
  en=language=='en'
  try:planned=self.core.plan(text,context)
  except (ValueError,TypeError) as error:
   return {'status':'needs_clarification','answer':str(error),'answers':[{'text':str(error)}],'task_kind':'language_solver_bridge','verified':False}
  if planned['status']=='not_applicable':return None
  if planned['status']=='needs_data':
   message=('Missing data: '+', '.join(planned['missing_roles'])) if en else 'Uzupełnij: '+', '.join(planned['questions'])+'.'
   return {'status':'needs_clarification','answer':message,'answers':[{'text':message}],'planning':planned,
           'task_kind':'language_solver_bridge','verified':False,'issues':[{'role':r} for r in planned['missing_roles']]}
  if planned['status']=='adapter_unavailable':
   message=('Required local tool is unavailable: ' if en else 'Brakuje lokalnego narzędzia: ')+', '.join(planned['missing_tools'])
   return {'status':'needs_clarification','answer':message,'answers':[{'text':message}],'planning':planned,'task_kind':'language_solver_bridge','verified':False}
  if planned['status']!='planned':
   concepts=set(planned.get('reading',{}).get('concepts',[]))
   if 'explain' in concepts and not concepts.intersection({'compute','operator_verb'}):return None
   if not concepts.intersection(NAMES.keys() | {'signal','budget'}):return None
   message=('Please clarify the requested operation and its conditions.' if en else planned.get('reason','Doprecyzuj działanie i jego warunki.'))
   return {'status':'needs_clarification','answer':message,'answers':[{'text':message}],'planning':planned,'task_kind':'language_solver_bridge','verified':False}

  plan=planned['plan'];task_id=hashlib.sha256((session+'\0'+json.dumps(plan,sort_keys=True,ensure_ascii=False)).encode()).hexdigest()[:32]
  runner=self.core.workflow_runner(self.application/'runtime/tsi_workflows')
  state=runner.run(task_id,plan,planned['inputs'])
  answer=[]
  for step in plan['steps']:
   record=state['records'].get(step['id'],{})
   if record.get('status')!='completed':continue
   r=record['response'].get('result',{})
   if 'operation' in r:
    label=NAMES.get(r['operation'],(r['operation'],r['operation']))[int(en)]
    value=r.get('value');answer.append(label+': '+(json.dumps(value,ensure_ascii=False) if isinstance(value,(list,dict,bool)) else str(value)))
   elif r.get('status')=='signal_analysis':
    labels={'trend':('trend','trend'),'periodic':('okresowość','periodicity'),'impulse':('impuls','impulse'),'level_shift':('zmiana poziomu','level shift'),'turning':('zmiana kierunku','turning point')}
    answer.append(('Detected patterns: ' if en else 'Rozpoznane cechy sygnału: ')+', '.join(labels.get(k,(k,k))[int(en)] for k in r.get('patterns',[])))
   elif r.get('schema')=='tsi.muz.budget_task/1':
    p=r['plan'];answer.append(('Budget draft prepared. Balance: ' if en else 'Projekt budżetu gotowy. Saldo: ')+format(Decimal(p['balance_gr'])/100,'.2f')+' PLN')
  solved=state['status']=='completed'
  if not solved:
   problem=state.get('consultation',{});message=('The next step needs data or verification: ' if en else 'Kolejny krok wymaga danych lub sprawdzenia: ')+str(problem.get('reason',state['status']))
   answer.append(message)
  message='\n'.join(answer)
  return {'status':'solved' if solved else 'needs_clarification','answer':message,'answers':[{'text':message}],
    'task_kind':'language_solver_bridge','verified':solved,'planning':planned,'workflow':state,
    'native_reader':{'version':5,'reader':'TSI weighted lexical/requirement matrices + learned role recurrence + evidence transformer',
      'model_id':next((d.get('model_id') for d in planned['reading'].get('goal_decisions',[]) if d.get('model_id')),None)},
    'verification':{'plan_steps_checked':solved,'scope':'Recognised concepts with explicit data; no arbitrary-language guarantee.'}}

def recheck(result,core):
 from .workflow import WorkflowRunner,digest
 from .workflow_checks import DEFAULT_CHECKS
 planned=result.get('planning',{});state=result.get('workflow',{})
 if planned.get('status')!='planned' or state.get('status')!='completed':return False
 plan=planned['plan'];inputs=planned['inputs'];revision=core.runtime_revision()
 if state.get('plan_sha256')!=digest(plan):return False
 resolver=WorkflowRunner.__new__(WorkflowRunner)
 for step in plan['steps']:
  r=state['records'].get(step['id'],{})
  if r.get('status')!='completed':return False
  request=resolver._resolve(step['request'],inputs,state['records'])
  if r.get('input_sha256')!=digest({'request':request,'inputs':inputs,'engine_revision':revision}):return False
  if r.get('response_sha256')!=digest(r['response']):return False
  if not DEFAULT_CHECKS[step['verify']](request,r['response'])['passed']:return False
 return True
