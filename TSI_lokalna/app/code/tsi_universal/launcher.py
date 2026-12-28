from pathlib import Path
import urllib.request,urllib.error,json,subprocess,sys,time,webbrowser,os
ROOT=Path(__file__).parent;url='http://127.0.0.1:8791'
def health():
 try:
  with urllib.request.urlopen(url+'/api/status',timeout=1) as r:return json.load(r)
 except (OSError,ValueError):return None
if '--stop' in sys.argv:
 try:
  instance=json.loads((ROOT/'runtime/instance.json').read_text(encoding='utf-8'))
  if instance.get('application')!='TSI-universal' or instance.get('port')!=8791:raise ValueError('Nieznany serwer.')
  request=urllib.request.Request(url+'/api/stop',data=json.dumps({'token':instance['token']}).encode(),headers={'Content-Type':'application/json','Origin':url})
  with urllib.request.urlopen(request,timeout=3):pass
  print('Zatrzymano TSI.')
 except (OSError,ValueError,KeyError) as e:print('TSI nie działa albo nie potwierdzono jego procesu:',e)
 sys.exit(0)
state=health()
if state and state.get('name')!='TSI':raise SystemExit('Port 8791 zajmuje inny program.')
if not state:
 (ROOT/'runtime').mkdir(exist_ok=True)
 with (ROOT/'runtime/server.stdout.log').open('ab') as out,(ROOT/'runtime/server.stderr.log').open('ab') as err:
  subprocess.Popen([sys.executable,'-X','utf8','-B',str(ROOT/'server.py'),'--port','8791'],cwd=ROOT,stdout=out,stderr=err,creationflags=getattr(subprocess,'CREATE_NO_WINDOW',0))
 for _ in range(100):
  time.sleep(.2);state=health()
  if state and state.get('name')=='TSI':break
 else:raise SystemExit('Panel nie wystartował. Zobacz TSI/runtime/server.stderr.log.')
webbrowser.open(url)
