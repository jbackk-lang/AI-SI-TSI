from pathlib import Path
import json,os,socket,subprocess,time,urllib.request
R=Path((str(__import__('pathlib').Path(__file__).resolve().parents[1] / 'app'))).resolve()
query="Get-CimInstance Win32_Process -Filter \"name = 'python.exe'\" | Select-Object ProcessId,ParentProcessId,CommandLine | ConvertTo-Json -Compress"
processes=json.loads(subprocess.check_output(['powershell','-NoProfile','-Command',query],text=True,encoding='utf-8-sig'));processes=[processes] if isinstance(processes,dict) else processes
matches=[p for p in processes if str(R/'dashboard_server.py').lower().replace('\\','/') in (p.get('CommandLine') or '').lower().replace('\\','/') and '--port 8795' in (p.get('CommandLine') or '')]
assert len(matches)<=2
if len(matches)==2:assert any(p['ParentProcessId']==q['ProcessId'] for p in matches for q in matches if p!=q)
for p in sorted(matches,key=lambda p:p['ParentProcessId'] in {q['ProcessId'] for q in matches},reverse=True):subprocess.run(['powershell','-NoProfile','-Command',f"Stop-Process -Id {int(p['ProcessId'])} -ErrorAction SilentlyContinue"])
for _ in range(30):
 try:
  with socket.create_connection(('127.0.0.1',8795),timeout=3):pass
 except ConnectionRefusedError:break
 time.sleep(.2)
else:raise RuntimeError('Port nadal zajęty.')
log=open(R/'runtime/server-current.log','ab')
p=subprocess.Popen([(str(__import__('pathlib').Path(__file__).resolve().parents[1] / 'python/python.exe')),'-X','utf8','-B',str(R/'dashboard_server.py'),'--port','8795'],cwd=R,stdin=subprocess.DEVNULL,stdout=log,stderr=subprocess.STDOUT,creationflags=getattr(subprocess,'CREATE_NO_WINDOW',0));log.close()
for _ in range(100):
 try:
  with urllib.request.urlopen('http://127.0.0.1:8795/start',timeout=2) as response:ready=response.status==200
  if ready:print('Walidator uruchomiony z bieżącymi poprawkami.',flush=True);break
 except OSError:pass
 if p.poll() is not None:raise RuntimeError('Serwer zakończył pracę.')
 time.sleep(.25)
else:raise RuntimeError('Serwer nie odpowiedział.')
