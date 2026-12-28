"""Application input/output contract for the local TSI service."""
from pathlib import Path
import json,threading,sys
class ApplicationTSI:
 def __init__(self,root,application,academic_executor=None):
  from tsi_activity import Activity
  self.activity=Activity();self.root=Path(root);self.application=application;self.lock=threading.RLock();self.core=None;from tsi_math_binding import load;self.math_service=load(self.root);self.academic_executor=lambda params:self.math_service.run('academic',params)
 def status(self):
  p=self.root/'tsi_shared/artifacts/shared_evidence/active.json'
  meta=json.loads(p.read_text(encoding='utf-8')) if p.exists() else {}
  return {'schema':'tsi.application/1','application':self.application,'status':'connected','evidence_model':meta.get('model_id'),'active_cores':meta.get('active_cores'),'inference_mode':meta.get('inference_mode','original'),'core_loaded':self.core is not None,'operations':['text','budget'] if self.application=='muz' else ['text','academic'],'dialogue_generator_deployed':bool(getattr(getattr(self,'dialogue',None),'runtime_status',{}).get('source_generator',{}).get('enabled')),'dialogue_runtime':getattr(getattr(self,'dialogue',None),'runtime_status',{}),'dialogue_service':'TSI/native-application','persistent_memory':'application-local','memory_operations':['status','focus','sleep','close','approve','reject','forget','undo','enabled','export','clear'],'mathematics_service':'TSI/integrated_math'}
 def run(self,request,context=None,memory_profile="local"):
  with self.activity.track(memory_profile):return self._run(request,context,memory_profile)
 def _run(self,request,context=None,memory_profile="local"):
  from application_source_routing import SourceRouting
  if not hasattr(self,'source_routing'):self.source_routing=SourceRouting(self.root)
  if not isinstance(request,dict):raise ValueError('Wymagany obiekt zadania.')
  prefer_source=self.source_routing.prefer(request,memory_profile)
  with self.lock:
   operation=request.get('operation','text')
   if operation in ('text','memory','new_conversation'):
    if operation=='text':
     if not isinstance(request.get('text'),str) or not 1<=len(request['text'].strip())<=12000:raise ValueError('Podaj polecenie do 12000 znaków.')
     if request.get('language','pl') not in ('pl','en'):raise ValueError('Nieznany język.')
    if operation=='text' and not prefer_source:
     from concept_reference import lookup
     definition=lookup(self.root,request['text'],request.get('language','pl'),request.get('task_context'))
     if definition is not None:return {'schema':'tsi.application/1','application':self.application,'operation':'text','response':definition,'connection':self.status()}
     from triangle_course import read_text
     import re,time
     text=request['text'];language=request.get('language','pl')
     if not hasattr(self,'triangle_turns'):self.triangle_turns={}
     previous=self.triangle_turns.get(memory_profile)
     follow=re.fullmatch(r'\s*[0-9]{1,5}(?:[.,][0-9]{1,6}|/[0-9]{1,5})?\s*°?\s*(?:i|oraz|and|;|,)\s*[0-9]{1,5}(?:[.,][0-9]{1,6}|/[0-9]{1,5})?\s*°?[.!]?\s*',text)
     probe=previous[1]+' '+text if previous and time.monotonic()-previous[0]<1800 and follow else text
     lesson=read_text(probe,language)
     active=request.get('task_context');intent=request.get('tutor_intent')
     if active and (intent or lesson is None or lesson.get('status')=='needs_clarification'):
      from application_tutor import respond
      result=respond(self.math_service,active,text,request.get('assistant_role','helper'),intent,language,request.get('hint_index',0),self.root)
      return {'schema':'tsi.application/1','application':self.application,'operation':'text','response':result,'connection':self.status()}
     if lesson is not None:
      if lesson.get('status')=='needs_clarification':
       if len(self.triangle_turns)>128:self.triangle_turns.pop(next(iter(self.triangle_turns)))
       self.triangle_turns[memory_profile]=(time.monotonic(),probe)
      else:self.triangle_turns.pop(memory_profile,None)
      return {'schema':'tsi.application/1','application':self.application,'operation':'text','response':lesson,'connection':self.status()}
     self.triangle_turns.pop(memory_profile,None)
    if operation=='new_conversation' and hasattr(self,'triangle_turns'):self.triangle_turns.pop(memory_profile,None)
    from application_dialogue_client import ApplicationDialogue
    if not hasattr(self,'dialogue'):self.dialogue=ApplicationDialogue(self.root)
    payload=request.get('params',{}) if operation=='memory' else dict(request,_prefer_source_dialogue=prefer_source)
    result=self.dialogue.request(operation,payload,memory_profile,progress=lambda phase:self.activity.phase(memory_profile,phase))
    if operation=='text' and result.get('status')=='equation_audit':
     from application_tutor import teach_audit
     result=teach_audit(result,request.get('task_context'),request.get('language','pl'))
    self.source_routing.observe(request,memory_profile,result,prefer_source)
    return {'schema':'tsi.application/1','application':self.application,'operation':operation,'response':result,'connection':self.status(),'execution_scope':'TSI dialogue with application-local persistent source memory'}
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
    result=self.math_service.run('text',{'text':text,'context':context,'language':request.get('language','pl')})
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

 def execute_tool(self,name,request,executor):
  with self.lock:
   from tsi_shared.core import MatrixCore,CONTRACTS
   CONTRACTS.setdefault('application.task',('operation','params'))
   if self.core is None:
    from tsi_shared.adapters import create_core
    self.core=create_core(academic=True)
    if self.academic_executor is not None:self.core.handlers['math.academic']=lambda slots:self.academic_executor(slots['params'])
   self.core.handlers['application.task']=lambda slots:self.math_service.run(name,slots['params'])
   try:
    response=self.core.run({'schema':'tsi.task_matrix/1','goal':'application.task','slots':{'operation':name,'params':request},'sources':['validator-'+name+'-input'],'interpretation':'explicit'})
   finally:self.core.handlers.pop('application.task',None)
   result=response['result']
   result['_tsi_connection']={'application':'math-validator','operation':name,'transport':response['schema'],'connection':self.status()}
   return result
