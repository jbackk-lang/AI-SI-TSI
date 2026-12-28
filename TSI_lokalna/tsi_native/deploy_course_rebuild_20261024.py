from pathlib import Path
import ast,json,os,shutil,socket,subprocess,time,urllib.request,uuid
W=Path(__file__).resolve().parent;S=W/'course-rebuild-20261024';R=Path((str(__import__('pathlib').Path(__file__).resolve().parents[1] / 'app'))).resolve()
assert json.loads((S/'checks.json').read_text())['correct']==36
for filename in ['triangle_course.py','teacher_tasks.py','application_tsi_gateway.py','dashboard_server.py']:ast.parse((S/filename).read_text(encoding='utf-8'))
node='C:/Users/jback/.cache/codex-runtimes/codex-primary-runtime/dependencies/node/bin/node.exe'
subprocess.run([node,'--check',str(S/'course-workbench.js')],check=True)
files={filename:S/filename for filename in ('triangle_course.py','teacher_tasks.py','application_tsi_gateway.py','dashboard_server.py')}
for filename in ('course-workbench.js','course-welcome.html','course-teacher.html'):files['dashboard/'+filename]=S/filename
for page in (S/'dashboard').glob('*.html'):files['dashboard/'+page.name]=page
backup=R/'backups'/('before-course-rebuild-20261024-'+uuid.uuid4().hex[:8])
for name in files:
 target=(R/name).resolve();assert target.is_relative_to(R)
 if target.exists():saved=backup/name;saved.parent.mkdir(parents=True,exist_ok=True);shutil.copy2(target,saved)
# Stop only a server identified by its exact application path and port.
query="Get-CimInstance Win32_Process -Filter \"name = 'python.exe'\" | Select-Object ProcessId,ParentProcessId,CommandLine | ConvertTo-Json -Compress"
processes=json.loads(subprocess.check_output(['powershell','-NoProfile','-Command',query],text=True,encoding='utf-8-sig'))
if isinstance(processes,dict):processes=[processes]
matches=[p for p in processes if str(R/'dashboard_server.py').lower().replace('\\','/') in (p.get('CommandLine') or '').lower().replace('\\','/') and '--port 8795' in (p.get('CommandLine') or '')]
assert len(matches)<=2,matches
if len(matches)==2:assert any(p['ParentProcessId']==q['ProcessId'] for p in matches for q in matches if p!=q),matches
for matched in sorted(matches,key=lambda p:p['ParentProcessId'] in {q['ProcessId'] for q in matches},reverse=True):
 subprocess.run(['powershell','-NoProfile','-Command',f"Stop-Process -Id {int(matched['ProcessId'])} -ErrorAction SilentlyContinue"],check=False)
for _ in range(30):
 try:
  with socket.create_connection(('127.0.0.1',8795),timeout=3):pass
 except ConnectionRefusedError:break
 time.sleep(.2)
else:raise RuntimeError('Nie zatrzymano właściwego serwera; bez zmiany plików.')
for name,source in files.items():
 target=(R/name).resolve();assert target.is_relative_to(R);target.parent.mkdir(exist_ok=True,parents=True);shutil.copy2(source,target)
# Seed a new bank only; existing teacher-owned content is never overwritten.
import sys;sys.path.insert(0,str(R))
from teacher_tasks import TeacherTasks
bank=TeacherTasks(R/'runtime/teacher_tasks.sqlite')
if not bank.list(admin=True)['tasks']:
 examples=[('triangle','basic','Trzeci kąt','W trójkącie dwa kąty mają 40° i 60°. Oblicz trzeci kąt.','80',{'model':'third','values':{'alpha':'40','beta':'60'}}),('triangle','secondary','Twierdzenie cosinusów','Boki a=3, b=4, c=5. Oblicz kąt γ naprzeciw boku c.','90',{'model':'sides','values':{'a':'3','b':'4','c':'5'}}),('triangle','university','Kąt wektorów','Oblicz kąt między u=[1,0] i v=[0,1].','90',{'model':'vectors','values':{'u':[1,0],'v':[0,1]}}),('geometry','basic','Pole prostokąta','Prostokąt ma boki 4 cm i 6 cm. Podaj pole w cm².','24',{}),('physics','secondary','Naprężenie','Siła 1000 N działa na przekrój 100 mm². Podaj naprężenie w MPa.','10',{}),('integral','university','Funkcja pierwotna','Wyznacz funkcję pierwotną x² i wyjaśnij znaczenie stałej C.','',{})]
 for topic,level,title,prompt,expected,params in examples:bank.edit(dict(action='save',topic=topic,level=level,title=title,prompt=prompt,expected=expected,params=params,hints=['Zapisz dane, szukaną wielkość i odpowiednią zależność.']))
log=open(R/'runtime/server-course-rebuild.log','ab')
python=(str(__import__('pathlib').Path(__file__).resolve().parents[1] / 'python/python.exe'))
process=subprocess.Popen([python,'-X','utf8','-B',str(R/'dashboard_server.py'),'--port','8795'],cwd=R,stdin=subprocess.DEVNULL,stdout=log,stderr=subprocess.STDOUT,creationflags=getattr(subprocess,'CREATE_NO_WINDOW',0));log.close()
ready=False
for _ in range(100):
 try:
  with urllib.request.urlopen('http://127.0.0.1:8795/start',timeout=2) as response:ready=response.status==200
  if ready:break
 except OSError:pass
 if process.poll() is not None:break
 time.sleep(.25)
report=dict(ready=ready,pid=process.pid,files=len(files),backup=str(backup),core_weights_changed=False)
(S/'deployment.json').write_text(json.dumps(report,indent=2),encoding='utf-8')
if not ready:raise RuntimeError('Nowy serwer nie wystartował; zachowana kopia plików i dziennik.')
print(json.dumps({k:v for k,v in report.items() if k!='backup'}),flush=True)
