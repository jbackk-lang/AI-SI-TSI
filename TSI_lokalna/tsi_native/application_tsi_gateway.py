"""Application input/output contract for the local TSI service."""
from pathlib import Path
import json,threading,sys
class ApplicationTSI:
 def __init__(self,root,application,academic_executor=None):
  self.root=Path(root);self.application=application;self.lock=threading.RLock();self.core=None;self.academic_executor=academic_executor
 def status(self):
  p=self.root/'tsi_shared/artifacts/shared_evidence/active.json'
  meta=json.loads(p.read_text(encoding='utf-8')) if p.exists() else {}
  return {'schema':'tsi.application/1','application':self.application,'status':'prepared','evidence_model':meta.get('model_id'),'core_loaded':self.core is not None,'operations':['text','budget'] if self.application=='muz' else ['text','academic'],'dialogue_generator_deployed':False}
 def run(self,request,context=None):
  if not isinstance(request,dict):raise ValueError('Wymagany obiekt zadania.')
  with self.lock:
   if self.core is None:
    manager=self.root/'code/manager'
    if manager.exists() and str(manager) not in sys.path:sys.path.insert(0,str(manager))
    from tsi_shared.adapters import create_core
    self.core=create_core(academic=self.application=='math-validator')
    if self.academic_executor is not None:self.core.handlers['math.academic']=lambda slots:self.academic_executor(slots['params'])
   operation=request.get('operation','text')
   if operation=='text':
    text=request.get('text')
    if not isinstance(text,str) or not 1<=len(text.strip())<=1500:raise ValueError('Podaj polecenie do 1500 znakow.')
    if request.get('language','pl') not in ('pl','en'):raise ValueError('Nieznany jezyk.')
    from tsi_shared.tasks import TaskService
    result=TaskService(self.root,core=self.core).reply(text,context,session=self.application,language=request.get('language','pl'))
    if result is None:result={'status':'needs_clarification','answer':'Doprecyzuj cel i dane zadania.','verified':False}
   elif operation=='budget' and self.application=='muz':
    from datetime import date
    if not context or not context.get('records'):return {'status':'needs_data','missing':['records'],'application':self.application}
    result=self.core.run({'schema':'tsi.task_matrix/1','goal':'muz.budget','slots':{'context':context,'today':date.today().isoformat(),'profile':{},'command':request.get('command','Przygotuj plan budzetu')},'sources':['muz-dashboard-records'],'interpretation':'explicit'})
   elif operation=='academic' and self.application=='math-validator':
    from input_validation import validate
    params=request.get('params',{})
    if not isinstance(params,dict):raise ValueError('Niepoprawne dane zadania.')
    validate(params)
    result=self.core.run({'schema':'tsi.task_matrix/1','goal':'math.academic','slots':{'task':params.get('task'),'params':params},'sources':['validator-dashboard-input'],'interpretation':'explicit'})
   else:raise ValueError('Nieobslugiwana operacja TSI.')
   return {'schema':'tsi.application/1','application':self.application,'operation':operation,'response':result,'connection':self.status(),'execution_scope':'Task orchestration and existing tools; dialogue generator not deployed'}
