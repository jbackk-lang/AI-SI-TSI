from pathlib import Path
import ast,hashlib,json,shutil,socket,subprocess,time,urllib.request,uuid
W=Path(__file__).resolve().parent;S=W/'application-memory-20261024'
assert json.loads((S/'checks.json').read_text())['correct']==10
python=(str(__import__('pathlib').Path(__file__).resolve().parents[1] / 'python/python.exe'))
reports=[]
for name,port in [('TSI-MUZ',8796),('TSI-math-validator-5',8795)]:
 root=(Path('C:/Users/jback/Downloads/a')/name).resolve();stage=S/name
 try:
  with socket.create_connection(('127.0.0.1',port),timeout=5):pass
 except ConnectionRefusedError:pass
 else:raise RuntimeError(f'{name}: serwer już działa; wymagany kontrolowany restart, pliki nie zostały zmienione.')
 files=[p for p in stage.rglob('*') if p.is_file() and (p.parent==stage and p.name in ('application_tsi_gateway.py','application_dialogue_client.py','application_dialogue_worker.py','dashboard_server.py') or p.parent==stage/'dashboard')]
 assert files
 backup=root/'backups'/('before-memory-20261024-'+uuid.uuid4().hex[:8])
 for source in files:
  relative=source.relative_to(stage);target=(root/relative).resolve();assert target.is_relative_to(root)
  if source.suffix=='.py':ast.parse(source.read_text(encoding='utf-8'))
  if target.exists():
   saved=backup/relative;saved.parent.mkdir(parents=True,exist_ok=True);shutil.copy2(target,saved)
  target.parent.mkdir(exist_ok=True,parents=True);shutil.copy2(source,target)
 runtime=root/'runtime';runtime.mkdir(exist_ok=True);log=open(runtime/'server-memory-20261024.log','ab')
 process=subprocess.Popen([python,'-X','utf8','-B',str(root/'dashboard_server.py'),'--port',str(port)],cwd=root,
  stdin=subprocess.DEVNULL,stdout=log,stderr=subprocess.STDOUT,creationflags=getattr(subprocess,'CREATE_NO_WINDOW',0));log.close()
 ready=False
 for _ in range(80):
  try:
   with urllib.request.urlopen(f'http://127.0.0.1:{port}/api/tsi/status',timeout=1) as response:status=json.load(response)
   ready=status.get('persistent_memory')=='application-local'
   if ready:break
  except OSError:pass
  if process.poll() is not None:break
  time.sleep(.25)
 report={'application':name,'port':port,'ready':ready,'pid':process.pid,'backup':str(backup),'files':len(files),'existing_weights_unchanged':True}
 reports.append(report);(S/'deployment.json').write_text(json.dumps(reports,indent=2),encoding='utf-8')
 if not ready:raise RuntimeError(f'{name}: sprawdź lokalny dziennik serwera; kopia poprzednich plików jest zachowana.')
 print(json.dumps({k:v for k,v in report.items() if k!='backup'}),flush=True)
