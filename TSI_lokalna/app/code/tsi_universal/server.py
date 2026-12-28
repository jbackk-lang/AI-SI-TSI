"""Local TSI application: strict same-origin writes, bounded uploads, no shell execution."""
from pathlib import Path
from http.server import BaseHTTPRequestHandler,ThreadingHTTPServer
from http.cookies import SimpleCookie
import json,secrets,threading,argparse,os
from assistant import Assistant

ROOT=Path(__file__).parent
def make_server(port=8791,root=ROOT):
 app=Assistant(root);lock=threading.Lock();nonce=secrets.token_urlsafe(32)
 class Handler(BaseHTTPRequestHandler):
  def host_ok(self):return self.headers.get('Host') in (f'127.0.0.1:{self.server.server_port}',f'localhost:{self.server.server_port}')
  def cookie_session(self):
   cookie=SimpleCookie()
   try:cookie.load(self.headers.get('Cookie',''))
   except Exception:pass
   value=cookie.get('tsi_universal_session');value=value.value if value else ''
   return value if len(value)==43 and all(c.isalnum() or c in '-_' for c in value) else None
  def session(self):return self.cookie_session() or secrets.token_urlsafe(32)
  def send(self,status,value,mime='application/json; charset=utf-8',session=None):
   body=json.dumps(value,ensure_ascii=False,allow_nan=False).encode('utf-8') if mime.startswith('application/json') else value
   self.send_response(status);self.send_header('Content-Type',mime);self.send_header('Content-Length',str(len(body)));self.send_header('Cache-Control','no-store');self.send_header('X-Content-Type-Options','nosniff');self.send_header('Referrer-Policy','no-referrer')
   if session and session!=self.cookie_session():self.send_header('Set-Cookie',f'tsi_universal_session={session}; Path=/; HttpOnly; SameSite=Strict')
   self.end_headers();self.wfile.write(body)
  def do_GET(self):
   if not self.host_ok():self.send(403,{'error':'Nieprawidłowy adres panelu.'});return
   session=self.session()
   if self.path=='/':self.send(200,(Path(root)/'web/index.html').read_bytes(),'text/html; charset=utf-8',session);return
   if self.path=='/api/status':self.send(200,app.status(),session=session);return
   if self.path=='/api/help':self.send(200,json.loads((Path(root)/'data/help.json').read_text(encoding='utf-8')),session=session);return
   if self.path=='/api/history':self.send(200,app.store.history(session),session=session);return
   self.send(404,{'error':'Nie znaleziono.'})
  def do_POST(self):
   if not self.host_ok() or self.headers.get('Origin') not in (f'http://127.0.0.1:{self.server.server_port}',f'http://localhost:{self.server.server_port}'):
    self.send(403,{'error':'Otwórz panel lokalnie.'});return
   if self.path not in ('/api/message','/api/upload','/api/stop','/api/new-conversation','/api/material'):self.send(404,{'error':'Nie znaleziono.'});return
   if self.headers.get_content_type()!='application/json':self.send(415,{'error':'Podaj JSON.'});return
   try:
    size=int(self.headers.get('Content-Length','0'));maximum=46*1024*1024 if self.path=='/api/upload' else (4*1024*1024 if self.path=='/api/material' else 100000)
    if not 0<size<=maximum:raise ValueError('Żądanie przekracza limit rozmiaru.')
    data=json.loads(self.rfile.read(size))
    if not isinstance(data,dict):raise ValueError('Podaj obiekt danych.')
    if self.path=='/api/new-conversation':
     self.send(200,{'status':'new_conversation','history':[]},session=secrets.token_urlsafe(32));return
    if self.path=='/api/stop':
     if not secrets.compare_digest(str(data.get('token','')),nonce):self.send(403,{'error':'Nieprawidłowy identyfikator serwera.'});return
     self.send(200,{'status':'stopping'});threading.Thread(target=self.server.shutdown,daemon=True).start();return
    session=self.session()
    with lock:
     if self.path=='/api/material':
      from document_material import manage
      result=manage(app,data,session)
     else:result=app.upload(data.get('files')) if self.path=='/api/upload' else app.handle(data,session)
    self.send(200,result,session=session)
   except (ValueError,TypeError,KeyError,OSError) as e:self.send(400,{'error':str(e)})
   except Exception:self.send(500,{'error':'Operacja nie została zakończona. Sprawdź lokalny dziennik.'})
  def log_message(self,format,*args):pass
 server=ThreadingHTTPServer(('127.0.0.1',port),Handler);server.daemon_threads=True
 server.instance={'pid':os.getpid(),'port':server.server_port,'token':nonce,'application':'TSI-universal'}
 return server

if __name__=='__main__':
 parser=argparse.ArgumentParser();parser.add_argument('--port',type=int,default=8791);args=parser.parse_args();server=make_server(args.port)
 path=ROOT/'runtime/instance.json';path.write_text(json.dumps(server.instance),encoding='utf-8')
 try:server.serve_forever()
 finally:
  server.server_close()
  try:
   if json.loads(path.read_text())['pid']==os.getpid():path.unlink()
  except (OSError,ValueError,KeyError):pass
