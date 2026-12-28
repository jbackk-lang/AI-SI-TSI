import argparse,json,sys,os,secrets,threading,webbrowser,subprocess
from pathlib import Path
from http.server import BaseHTTPRequestHandler,ThreadingHTTPServer
from urllib.parse import urlsplit,parse_qs
ROOT=Path(__file__).resolve().parent;RUNTIME=ROOT.parent/'runtime'
ROUTES={'/':'index.html','/start':'course-welcome.html','/akademickie':'academic.html','/geometria':'geometry.html','/fizyka':'physics.html','/slownik':'glossary.html','/nauczyciel':'course-teacher.html'}
NOTICE='''<!doctype html><html lang="pl"><meta charset="utf-8"><title>Demo</title><main><h1>Funkcja pełnej wersji TSI</h1><p>Swobodny odczyt opisów, rozmowa, nauka i pamięć modelu TSI nie są dołączone do demo.</p><p>W demo możesz korzystać z równań, wykresów, całek, macierzy, geometrii, jednostek i fizyki.</p><a href="/start">Wróć do menu</a></main><script src="/unified-menu.js"></script><script src="/demo-ui.js"></script></html>'''
def worker():
 from demo_backend import compute
 try:
  request=json.load(sys.stdin);result=compute(request['path'],request['data']);print(json.dumps(result,ensure_ascii=False,default=str))
 except Exception as e:print(json.dumps({'error':str(e)},ensure_ascii=False))
class Handler(BaseHTTPRequestHandler):
 def log_message(self,*args):pass
 def send(self,status,value,kind='application/json; charset=utf-8'):
  body=value if isinstance(value,bytes) else json.dumps(value,ensure_ascii=False).encode('utf-8');self.send_response(status);self.send_header('Content-Type',kind);self.send_header('Content-Length',str(len(body)));self.send_header('Cache-Control','no-store');self.send_header('X-Content-Type-Options','nosniff');self.end_headers();self.wfile.write(body)
 def valid(self):
  return self.headers.get('Host') in ('127.0.0.1:'+str(self.server.server_port),'localhost:'+str(self.server.server_port)) and (not self.headers.get('Origin') or self.headers['Origin'] in ('http://127.0.0.1:'+str(self.server.server_port),'http://localhost:'+str(self.server.server_port)))
 def do_GET(self):
  if not self.valid():self.send(403,{'error':'Host not allowed'});return
  url=urlsplit(self.path);path=url.path
  if path=='/api/teacher-tasks':self.send(200,{'tasks':[]});return
  if path=='/api/ai/status':self.send(200,{'configured':False,'enabled':False,'has_key':False,'demo':True});return
  if path in ('/zadania-tekstowe','/matryca','/lekcje'):self.send(200,NOTICE.encode('utf-8'),'text/html; charset=utf-8');return
  name=ROUTES.get(path)
  if not name and path.startswith('/') and path.count('/')==1 and Path(path).suffix in ('.js','.css'):
   name=path[1:]
   aliases={'virtual-assistant.js':'virtual_assistant.js','protected-panel-locale.js':'protected_panel_locale.js'}
   name=aliases.get(name,name)
  file=ROOT/'dashboard'/name if name else None
  if file is None or not file.is_file():self.send(404,{'error':'Not found'});return
  self.send(200,file.read_bytes(),'text/javascript; charset=utf-8' if file.suffix=='.js' else 'text/css; charset=utf-8' if file.suffix=='.css' else 'text/html; charset=utf-8')
 def do_POST(self):
  if not self.valid():self.send(403,{'error':'Origin not allowed'});return
  try:
   n=int(self.headers.get('Content-Length','0'))
   if not 0<n<=200000:raise ValueError('Za dużo danych / Too much data')
   data=json.loads(self.rfile.read(n))
   if not isinstance(data,dict):raise ValueError('JSON object required')
   if self.path=='/api/demo/stop':
    if data.get('token')!=self.server.stop_token:self.send(403,{'error':'Token mismatch'});return
    self.send(200,{'stopped':True});threading.Thread(target=self.server.shutdown,daemon=True).start();return
   if self.path=='/api/tsi':self.send(200,{'reply':'Demo nie zawiera modelu TSI. Wybierz narzędzie matematyczne. / This demo does not include the TSI model. Choose a mathematical tool.','state':'demo','answers':[{'reply':'Demo bez modelu TSI / Demo without the TSI model'}]});return
   process=subprocess.run([sys.executable,'-X','utf8','-B',str(Path(__file__)), '--worker'],input=json.dumps({'path':self.path,'data':data}),text=True,encoding='utf-8',capture_output=True,timeout=45,creationflags=getattr(subprocess,'CREATE_NO_WINDOW',0))
   if process.returncode:raise ValueError('Obliczenie zakończyło się błędem / Calculation failed')
   result=json.loads(process.stdout);self.send(400 if 'error' in result else 200,result)
  except subprocess.TimeoutExpired:self.send(408,{'error':'Przekroczono 45 sekund obliczeń. Uprość wzór / Calculation exceeded 45 seconds. Simplify the expression.'})
  except Exception as e:self.send(400,{'error':str(e)})
def main():
 p=argparse.ArgumentParser();p.add_argument('--worker',action='store_true');p.add_argument('--stop',action='store_true');p.add_argument('--open',action='store_true');p.add_argument('--port',type=int,default=8797);args=p.parse_args()
 if args.worker:worker();return
 if args.stop:
  import urllib.request
  info=json.loads((RUNTIME/'instance.json').read_text());url='http://127.0.0.1:'+str(int(info['port']))+'/api/demo/stop'
  req=urllib.request.Request(url,json.dumps({'token':info['token']}).encode(),headers={'Content-Type':'application/json'})
  with urllib.request.urlopen(req,timeout=5) as response:print(response.read().decode())
  return
 server=None
 for port in range(args.port,args.port+20):
  try:server=ThreadingHTTPServer(('127.0.0.1',port),Handler);break
  except OSError:continue
 if server is None:raise RuntimeError('Brak wolnego portu / No free port')
 server.stop_token=secrets.token_urlsafe(32);RUNTIME.mkdir(exist_ok=True);(RUNTIME/'instance.json').write_text(json.dumps({'port':server.server_port,'token':server.stop_token}))
 url='http://127.0.0.1:'+str(server.server_port)+'/start';print('TSI Math DEMO: '+url,flush=True)
 if args.open:threading.Timer(1,lambda:webbrowser.open(url)).start()
 try:server.serve_forever()
 except KeyboardInterrupt:pass
 finally:server.server_close()
if __name__=='__main__':main()
