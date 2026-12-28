from pathlib import Path
import shutil,datetime,ast
root=Path((str(__import__('pathlib').Path(__file__).resolve().parents[1] / 'app')));p=root/'application_tsi_gateway.py';s=p.read_text(encoding='utf-8')
method="""
 def execute_tool(self,name,request,executor):
  with self.lock:
   from tsi_shared.core import MatrixCore,CONTRACTS
   CONTRACTS.setdefault('application.task',('operation','params'))
   if self.core is None:
    from tsi_shared.adapters import create_core
    self.core=create_core(academic=True)
    if self.academic_executor is not None:self.core.handlers['math.academic']=lambda slots:self.academic_executor(slots['params'])
   self.core.handlers['application.task']=lambda slots:executor(slots['params'])
   try:
    response=self.core.run({'schema':'tsi.task_matrix/1','goal':'application.task','slots':{'operation':name,'params':request},'sources':['validator-'+name+'-input'],'interpretation':'explicit'})
   finally:self.core.handlers.pop('application.task',None)
   result=response['result']
   result['_tsi_connection']={'application':'math-validator','operation':name,'transport':response['schema'],'connection':self.status()}
   return result
"""
if ' def execute_tool(' not in s:s+=method
server=root/'dashboard_server.py';code=server.read_text(encoding='utf-8')
needle='class Handler(BaseHTTPRequestHandler):'
wrap="""def _tsi_bound_tool(name,tool):
 def execute(request):return TSI_APPLICATION.execute_tool(name,request,tool)
 return execute
for _tsi_tool in ('solve','story','foundations','equation_study','equation_import','quantum_linear','language_bridge','vocabulary'):
 globals()[_tsi_tool]=_tsi_bound_tool(_tsi_tool,globals()[_tsi_tool])

"""
if 'def _tsi_bound_tool(' not in code:code=code.replace(needle,wrap+needle)
backup=root/'backups'/('before-tsi-all-routes-'+datetime.datetime.now().strftime('%Y%m%d-%H%M%S'));backup.mkdir(parents=True)
for f in (p,server):shutil.copy2(f,backup/f.name)
ast.parse(s);ast.parse(code);p.write_text(s,encoding='utf-8');server.write_text(code,encoding='utf-8');print('Existing validator tools bound to the same application task protocol')
