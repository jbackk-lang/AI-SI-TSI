"""Move mathematical execution behind one TSI-owned service; preserve host backup."""
from pathlib import Path
import shutil,json,hashlib,datetime
W=Path(__file__).resolve().parent
host=Path((str(__import__('pathlib').Path(__file__).resolve().parents[1] / 'app')))
tsi=Path((str(__import__('pathlib').Path(__file__).resolve().parents[1] / 'tsi_general')))
dest=tsi/'integrated_math'
if dest.exists():raise RuntimeError('Existing service must be reviewed before overwrite')
stamp=datetime.datetime.now().strftime('%Y%m%d-%H%M%S');backup=host/'backups'/('before-consolidated-math-'+stamp);backup.mkdir(parents=True)
gateway=host/'application_tsi_gateway.py';shutil.copy2(gateway,backup/gateway.name)
ignore=shutil.ignore_patterns('__pycache__','.pytest_cache','backups','training','tests','*.pyc','.git')
for name in ('code','tsi_shared','samples'):shutil.copytree(host/name,dest/name,ignore=ignore)
# This backend has no HTTP listener. Existing exact workers, limits and validation remain.
server=(host/'dashboard_server.py').read_text(encoding='utf-8').split('from application_tsi_gateway import ApplicationTSI')[0]
server=server.replace("os.chdir(ROOT);sys.path.insert(0,str(ROOT/'code/manager'))","os.chdir(ROOT);sys.path.insert(0,str(ROOT/'code/manager'))")
server=server.replace("from admin_auth import AdminAuth,protected,login_page\n",'')
server='\n'.join(line for line in server.splitlines() if not line.startswith('ADMIN_AUTH='))+'\n'
(dest/'backend.py').write_text(server,encoding='utf-8')
(dest/'worker.py').write_text('''from pathlib import Path
import json,sys
ROOT=Path(__file__).resolve().parent
sys.path.insert(0,str(ROOT))
try:
 import backend
 request=json.load(sys.stdin)
 operations={name:getattr(backend,name) for name in ('solve','story','academic','foundations','equation_study','equation_import','quantum_linear','language_bridge','vocabulary')}
 if request.get('schema')!='tsi.math/1' or request.get('operation') not in operations or not isinstance(request.get('params'),dict):raise ValueError('Invalid mathematical task contract')
 result=operations[request['operation']](request['params'])
 print(json.dumps({'schema':'tsi.math/1','result':result},ensure_ascii=True))
except Exception as error:
 print(json.dumps({'schema':'tsi.math/1','error':str(error),'error_type':type(error).__name__},ensure_ascii=True))
 sys.exit(1)
''',encoding='utf-8')
client='''from pathlib import Path
import json,subprocess,sys,os
class MathService:
 def __init__(self,root):self.root=Path(root)
 def run(self,operation,params):
  payload={'schema':'tsi.math/1','operation':operation,'params':params}
  try:proc=subprocess.run([sys.executable,'-X','utf8','-B',str(self.root/'worker.py')],input=json.dumps(payload),capture_output=True,text=True,encoding='utf-8',cwd=self.root,timeout=150,env=dict(os.environ,OMP_NUM_THREADS='1',MKL_NUM_THREADS='1'))
  except subprocess.TimeoutExpired:raise ValueError('Przekroczono limit modułu matematycznego TSI.') from None
  try:reply=json.loads(proc.stdout)
  except ValueError:raise ValueError('Niepoprawna odpowiedź modułu matematycznego TSI.') from None
  if proc.returncode or 'error' in reply:raise ValueError(reply.get('error','Moduł matematyczny TSI nie odpowiedział.'))
  if reply.get('schema')!='tsi.math/1':raise ValueError('Niezgodna wersja modułu matematycznego.')
  return reply['result']
'''
(dest/'client.py').write_text(client,encoding='utf-8');(dest/'__init__.py').write_text('from .client import MathService\n',encoding='utf-8')
# App binding uses the TSI service, not the old executor supplied by the dashboard.
binding='''from pathlib import Path
import json,importlib.util
def load(root):
 config=json.loads((Path(root)/'tsi_math_service.json').read_text(encoding='utf-8'))
 service=(Path(root)/config['root']).resolve()
 spec=importlib.util.spec_from_file_location('tsi_integrated_math_client',service/'client.py');module=importlib.util.module_from_spec(spec);spec.loader.exec_module(module)
 return module.MathService(service)
'''
(host/'tsi_math_binding.py').write_text(binding,encoding='utf-8')
(host/'tsi_math_service.json').write_text(json.dumps({'schema':'tsi.math/1','root':'../AI-SI-TSI/TSI/integrated_math'},indent=2),encoding='utf-8')
text=gateway.read_text(encoding='utf-8')
old='self.core=None;self.academic_executor=academic_executor'
new="self.core=None;from tsi_math_binding import load;self.math_service=load(self.root);self.academic_executor=lambda params:self.math_service.run('academic',params)"
assert old in text;text=text.replace(old,new)
old="self.core.handlers['application.task']=lambda slots:executor(slots['params'])"
assert old in text;text=text.replace(old,"self.core.handlers['application.task']=lambda slots:self.math_service.run(name,slots['params'])")
text=text.replace("'dialogue_generator_deployed':False","'dialogue_generator_deployed':False,'mathematics_service':'TSI/integrated_math'")
gateway.write_text(text,encoding='utf-8')
files=[dict(path=str(p.relative_to(dest)).replace('\\','/'),bytes=p.stat().st_size,sha256=hashlib.sha256(p.read_bytes()).hexdigest()) for p in dest.rglob('*') if p.is_file()]
report=dict(schema='tsi.math/1',files=len(files),bytes=sum(p['bytes'] for p in files),backup=str(backup),canonical_service=str(dest),weights_fused=False,application_restarted=False,manifest=files)
(dest/'manifest.json').write_text(json.dumps(report,ensure_ascii=False,indent=2),encoding='utf-8')
(W/'consolidated-math-install.json').write_text(json.dumps({k:v for k,v in report.items() if k!='manifest'},indent=2),encoding='utf-8')
print(json.dumps({k:v for k,v in report.items() if k!='manifest'}),flush=True)
