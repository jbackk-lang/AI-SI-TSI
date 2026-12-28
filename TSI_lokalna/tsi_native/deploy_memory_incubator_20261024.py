"""Deploy tested local memory integration, keeping existing weights and private data."""
from pathlib import Path
import ast,hashlib,http.cookiejar,json,os,shutil,socket,subprocess,time,urllib.request,uuid
W=Path(__file__).resolve().parent;R=W/'incubator-20261024-v1';APP=Path((str(__import__('pathlib').Path(__file__).resolve().parents[1] / 'tsi_general'))).resolve()
assert APP.name=='TSI' and APP.parent.name=='AI-SI-TSI'
checks=json.loads((R/'http-checks.json').read_text(encoding='utf-8'));assert checks['checks_correct']==checks['checks_total']==20
assert json.loads((R/'latest-application-check.json').read_text(encoding='utf-8'))['correct']==3
files={'assistant.py':R/'app/assistant.py','server.py':R/'app/server.py',
       'web/index.html':R/'app/web/index.html','memory_incubator.py':W/'memory_incubator.py',
       'memory_incubator_service.py':W/'memory_incubator_service.py'}
for name,source in files.items():
 assert source.is_file()
 if name.endswith('.py'):ast.parse(source.read_text(encoding='utf-8'))
backup=APP/'archive'/('before-memory-incubator-20261024-'+uuid.uuid4().hex[:8]);backup.mkdir(parents=True)
configuration=json.loads((APP/'config.json').read_text(encoding='utf-8'))
old_sha=configuration['core_sha256']
for name in [*files,'config.json']:
 target=(APP/name).resolve();assert target.is_relative_to(APP)
 if target.exists():
  saved=backup/name;saved.parent.mkdir(parents=True,exist_ok=True);shutil.copy2(target,saved)
instance=json.loads((APP/'runtime/instance.json').read_text(encoding='utf-8'))
assert instance['application']=='TSI-universal' and instance['port']==8791
base='http://127.0.0.1:8791'
request=urllib.request.Request(base+'/api/stop',data=json.dumps(dict(token=instance['token'])).encode(),headers={'Content-Type':'application/json','Origin':base})
try:
 urllib.request.urlopen(request,timeout=10).read()
except urllib.error.URLError as error:
 # A stopped local server needs no shutdown. Other failures must abort.
 if not isinstance(error.reason, ConnectionRefusedError):raise
for _ in range(100):
 try:
  with socket.create_connection(('127.0.0.1',8791),timeout=.2):pass
 except OSError:break
 time.sleep(.1)
else:raise RuntimeError('Old server has not stopped; no application files were changed')
def atomic_write(target,content):
 target=target.resolve();assert target.is_relative_to(APP)
 temporary=target.with_name(target.name+'.incubator-'+uuid.uuid4().hex[:8]);assert temporary.resolve().is_relative_to(APP)
 temporary.write_bytes(content);temporary.replace(target)
for name,source in files.items():atomic_write(APP/name,source.read_bytes())
configuration['memory_incubator']={'enabled':True,'buffer':{'initial_entries':10000,'maximum_entries':200000,
 'initial_text_bytes':67108864,'maximum_text_bytes':1073741824}}
assert configuration['core_sha256']==old_sha
atomic_write(APP/'config.json',json.dumps(configuration,ensure_ascii=False,indent=2).encode())
python=Path((str(__import__('pathlib').Path(__file__).resolve().parents[1] / 'python/python.exe')))
log=open(APP/'runtime/server-incubator.log','ab')
process=subprocess.Popen([str(python),'-X','utf8','-B',str(APP/'server.py'),'--port','8791'],cwd=APP,
 stdin=subprocess.DEVNULL,stdout=log,stderr=subprocess.STDOUT,creationflags=getattr(subprocess,'CREATE_NO_WINDOW',0))
log.close()
ready=False
for _ in range(100):
 try:
  with urllib.request.urlopen(base+'/api/status',timeout=1) as response:
   status=json.load(response);ready=status.get('name')=='TSI'
  if ready:break
 except OSError:pass
 if process.poll() is not None:break
 time.sleep(.2)
report=dict(deployed=ready,port=8791,pid=process.pid,backup=str(backup),core_weights_unchanged=True,
            private_memory_not_copied=True,files={name:hashlib.sha256((APP/name).read_bytes()).hexdigest() for name in files})
(R/'deployment.json').write_text(json.dumps(report,indent=2),encoding='utf-8')
if not ready:
 for name in [*files,'config.json']:
  saved=backup/name
  if saved.exists():atomic_write(APP/name,saved.read_bytes())
 rollback_log=open(APP/'runtime/server-incubator-rollback.log','ab')
 subprocess.Popen([str(python),'-X','utf8','-B',str(APP/'server.py'),'--port','8791'],cwd=APP,
  stdin=subprocess.DEVNULL,stdout=rollback_log,stderr=subprocess.STDOUT,creationflags=getattr(subprocess,'CREATE_NO_WINDOW',0))
 rollback_log.close();raise RuntimeError('New server did not start; restored the previous application files')
print(json.dumps({k:v for k,v in report.items() if k not in ('backup','files')}),flush=True)
