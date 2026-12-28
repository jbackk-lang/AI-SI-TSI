from pathlib import Path
import urllib.request,urllib.error,socket,subprocess,sys,time,json,os
W=Path(__file__).resolve().parent;results=[]
for name,port in [('TSI-math-validator-5',8795),('TSI-MUZ',8796)]:
 root=Path('C:/Users/jback/Downloads/a')/name
 try:
  with socket.create_connection(('127.0.0.1',port),timeout=1):occupied=True
 except OSError:occupied=False
 if occupied:
  with urllib.request.urlopen(f'http://127.0.0.1:{port}/api/tsi/status',timeout=10) as response:status=json.load(response)
  results.append(dict(application=name,port=port,already_running=True,status=status));continue
 (root/'runtime').mkdir(exist_ok=True)
 with (root/'runtime/connected-panel.log').open('ab') as log:
  process=subprocess.Popen([sys.executable,'-X','utf8','-B','dashboard_server.py','--port',str(port)],cwd=root,stdout=log,stderr=log,creationflags=subprocess.CREATE_NO_WINDOW if os.name=='nt' else 0,env=dict(os.environ,OMP_NUM_THREADS='1',MKL_NUM_THREADS='1'))
 for _ in range(50):
  if process.poll() is not None:raise RuntimeError(name+' did not start; inspect runtime/connected-panel.log')
  try:
   with urllib.request.urlopen(f'http://127.0.0.1:{port}/api/tsi/status',timeout=2) as response:status=json.load(response)
   if status.get('status')!='connected':raise RuntimeError('Unexpected connection status')
   break
  except (urllib.error.URLError,TimeoutError):time.sleep(1)
 else:raise RuntimeError(name+' startup exceeded test interval')
 row=dict(application=name,port=port,pid=process.pid,status=status);results.append(row);print(json.dumps(row),flush=True)
(W/'connected-panels-20261023.json').write_text(json.dumps(results,indent=2),encoding='utf-8')
