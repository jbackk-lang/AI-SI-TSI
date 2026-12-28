"""Local TSI application: strict same-origin writes, bounded uploads, no shell execution."""
from pathlib import Path
from http.server import BaseHTTPRequestHandler,ThreadingHTTPServer
from http.cookies import SimpleCookie
import json,secrets,threading,argparse,os,time,socket,re
from assistant import Assistant

ROOT=Path(__file__).parent
class ExclusiveHTTPServer(ThreadingHTTPServer):
 allow_reuse_address=False
 def server_bind(self):
  if os.name=='nt':self.socket.setsockopt(socket.SOL_SOCKET,socket.SO_EXCLUSIVEADDRUSE,1)
  super().server_bind()
def make_server(port=8791,root=ROOT,cookie_prefix='tsi',shutdown_grace=10):
 app=Assistant(root);lock=threading.Lock();activity_lock=threading.Lock();activities={};clients={};client_lock=threading.Lock();last_client_closed=[None];nonce=secrets.token_urlsafe(32)
 def activity(session,phase,busy=True):
  with activity_lock:
   if len(activities)>128:
    expired=[key for key,value in activities.items() if time.monotonic()-value['updated']>300]
    for key in expired:activities.pop(key,None)
   previous=activities.get(session,{})
   used=list(previous.get('used',[])) if previous.get('busy') else []
   if phase not in used:used.append(phase)
   activities[session]=dict(phase=phase,busy=busy,used=used,updated=time.monotonic())
 class Handler(BaseHTTPRequestHandler):
  def host_ok(self):return self.headers.get('Host') in (f'127.0.0.1:{self.server.server_port}',f'localhost:{self.server.server_port}')
  def cookie_session(self):
   cookie=SimpleCookie()
   try:cookie.load(self.headers.get('Cookie',''))
   except Exception:pass
   value=cookie.get(cookie_prefix+'_universal_session');value=value.value if value else ''
   return value if len(value)==43 and all(c.isalnum() or c in '-_' for c in value) else None
  def session(self):return self.cookie_session() or secrets.token_urlsafe(32)
  def memory_profile(self,session):
   cookie=SimpleCookie()
   try:cookie.load(self.headers.get('Cookie',''))
   except Exception:pass
   value=cookie.get(cookie_prefix+'_memory_profile');value=value.value if value else ''
   return value if len(value)==43 and all(c.isalnum() or c in '-_' for c in value) else session
  def send(self,status,value,mime='application/json; charset=utf-8',session=None):
   body=json.dumps(value,ensure_ascii=False,allow_nan=False).encode('utf-8') if mime.startswith('application/json') else value
   self.send_response(status);self.send_header('Content-Type',mime);self.send_header('Content-Length',str(len(body)));self.send_header('Cache-Control','no-store');self.send_header('X-Content-Type-Options','nosniff');self.send_header('Referrer-Policy','no-referrer')
   if session and session!=self.cookie_session():self.send_header('Set-Cookie',f'{cookie_prefix}_universal_session={session}; Path=/; HttpOnly; SameSite=Strict')
   if getattr(self,'memory_profile_id',None):self.send_header('Set-Cookie',f'{cookie_prefix}_memory_profile={self.memory_profile_id}; Path=/; Max-Age=31536000; HttpOnly; SameSite=Strict')
   self.end_headers();self.wfile.write(body)
  def do_GET(self):
   if not self.host_ok():self.send(403,{'error':'Nieprawidłowy adres panelu.'});return
   session=self.session()
   self.memory_profile_id=self.memory_profile(session)
   if self.path=='/':self.send(200,(Path(root)/'web/index.html').read_bytes(),'text/html; charset=utf-8',session);return
   if self.path=='/api/activity':
    with activity_lock:state=activities.get(session,dict(phase='idle',busy=False,used=[])).copy()
    state.pop('updated',None);state['runtime_revision']=getattr(app,'RUNTIME_REVISION','legacy');state['pending_task_support']=hasattr(getattr(app,'_task_service',None),'pending');self.send(200,state,session=session);return
   if self.path=='/api/health':self.send(200,dict(name='TSI',application='TSI-universal',runtime_revision=getattr(app,'RUNTIME_REVISION','legacy')),session=session);return
   if self.path=='/api/status':self.send(200,app.status(),session=session);return
   if self.path=='/api/help':self.send(200,json.loads((Path(root)/'data/help.json').read_text(encoding='utf-8')),session=session);return
   if self.path=='/api/history':self.send(200,app.store.history(session),session=session);return
   self.send(404,{'error':'Nie znaleziono.'})
  def do_POST(self):
   if not self.host_ok() or self.headers.get('Origin') not in (f'http://127.0.0.1:{self.server.server_port}',f'http://localhost:{self.server.server_port}'):
    self.send(403,{'error':'Otwórz panel lokalnie.'});return
   if self.path not in ('/api/chronoproces/inspect','/api/message','/api/upload','/api/stop','/api/new-conversation','/api/material','/api/incubator','/api/lexicon','/api/teacher','/api/client','/api/feedback'):self.send(404,{'error':'Nie znaleziono.'});return
   if self.headers.get_content_type()!='application/json':self.send(415,{'error':'Podaj JSON.'});return
   try:
    started=time.perf_counter()
    size=int(self.headers.get('Content-Length','0'));maximum=46*1024*1024 if self.path=='/api/upload' else (4*1024*1024 if self.path=='/api/material' else 100000)
    if not 0<size<=maximum:raise ValueError('Żądanie przekracza limit rozmiaru.')
    data=json.loads(self.rfile.read(size))
    if not isinstance(data,dict):raise ValueError('Podaj obiekt danych.')
    session=self.session();self.memory_profile_id=self.memory_profile(session)
    if self.path=='/api/chronoproces/inspect':
     from chronoproces_inspect import build_probe
     inspect=build_probe(Path(root)/'tsi_chronoproces_adapter',app.engine/'tsi_shared/workflow.py',Path(root)/'runtime/chronoproces')
     self.send(200,inspect(data),session=session);return
    if self.path=='/api/client':
     identifier=data.get('id','');action=data.get('action')
     if not isinstance(identifier,str) or not re.fullmatch(r'[a-f0-9-]{36}',identifier) or action not in ('open','ping','close'):raise ValueError('Invalid panel lifecycle event')
     with client_lock:
      if action=='close':
       clients.pop(identifier,None)
       if not clients:last_client_closed[0]=time.monotonic()
      else:
       clients[identifier]=time.monotonic();last_client_closed[0]=None
     self.send(200,{'status':'registered' if action!='close' else 'closing','shutdown_grace_seconds':shutdown_grace},session=session);return
    if self.path=='/api/new-conversation':
     self.send(200,{'status':'new_conversation','history':[]},session=secrets.token_urlsafe(32));return
    if self.path=='/api/stop':
     if not secrets.compare_digest(str(data.get('token','')),nonce):self.send(403,{'error':'Nieprawidłowy identyfikator serwera.'});return
     self.send(200,{'status':'stopping'});threading.Thread(target=self.server.shutdown,daemon=True).start();return
    if self.path in ('/api/message','/api/teacher'):
     from tsi_teacher.service import TeacherService
     activity(session,'tsi')
    with lock:
     if self.path in ('/api/message','/api/teacher'):
      if not hasattr(app,'_teacher_service'):app._teacher_service=TeacherService(root)
      app._teacher_service.progress=lambda phase:activity(session,phase)
     if self.path=='/api/teacher':
      from tsi_teacher.service import TeacherService
      if not hasattr(app,'_teacher_service'):app._teacher_service=TeacherService(root)
      result=app._teacher_service.manage(data)
     elif self.path=='/api/lexicon':
      result=app.lexicon().manage(self.memory_profile_id,data)
     elif self.path=='/api/incubator':
      result=app.incubator().manage(self.memory_profile_id,data,session=session)
     elif self.path=='/api/feedback':
      from answer_feedback import AnswerFeedbackMemory
      feedback=AnswerFeedbackMemory(app.store)
      if data.get('action')=='resolve':
       result=feedback.resolve(self.memory_profile_id,data.get('id'))
      else:
       result=feedback.save(session,self.memory_profile_id,data.get('response_ref'),data.get('correction',''),data.get('note',''))
     elif self.path=='/api/material':
      from document_material import manage
      result=manage(app,data,session)
     else:result=app.upload(data.get('files')) if self.path=='/api/upload' else app.handle(data,session,memory_profile=self.memory_profile_id)
    if self.path=='/api/message' and isinstance(result,dict) and not result.get('feedback_ref') and not result.get('self_validation_request') and result.get('correction_memory',{}).get('state')!='conflict':
     from context_memory import memory
     result['feedback_ref']=memory(app,session).response(data.get('text',''),result)
    if self.path in ('/api/message','/api/teacher'):
     if result.get('answer_path')=='explicit_courtesy_rules' or result.get('status')=='approved_local_knowledge':activity(session,'local')
     app._teacher_service.progress=None
     with activity_lock:
      if session in activities:activities[session]['busy']=False
    if self.path=='/api/message':result.setdefault('response_timing',{})['server_ms']=round((time.perf_counter()-started)*1000,3)
    result['application_revision']=getattr(app,'RUNTIME_REVISION','legacy')
    self.send(200,result,session=session)
   except (ValueError,TypeError,KeyError,OSError) as e:
    if 'session' in locals():activity(session,'error',False)
    self.send(400,{'error':str(e)})
   except Exception:
    if 'session' in locals():activity(session,'error',False)
    self.send(500,{'error':'Operacja nie została zakończona. Sprawdź lokalny dziennik.'})
  def log_message(self,format,*args):pass
 server=ExclusiveHTTPServer(('127.0.0.1',port),Handler);server.daemon_threads=True
 def close_when_unused():
  while not getattr(server,'lifecycle_finished',False):
   time.sleep(.5)
   with client_lock:
    stale=[identifier for identifier,seen in clients.items() if time.monotonic()-seen>150]
    for identifier in stale:clients.pop(identifier,None)
    if stale and not clients and last_client_closed[0] is None:last_client_closed[0]=time.monotonic()
    should_close=not clients and last_client_closed[0] is not None and time.monotonic()-last_client_closed[0]>=shutdown_grace
   with activity_lock:busy=any(state.get('busy') for state in activities.values())
   if should_close and not busy:
    server.shutdown();break
 threading.Thread(target=close_when_unused,daemon=True).start()
 server.instance={'pid':os.getpid(),'port':server.server_port,'token':nonce,'application':'TSI-universal'}
 return server

if __name__=='__main__':
 parser=argparse.ArgumentParser();parser.add_argument('--port',type=int,default=8791);args=parser.parse_args();server=make_server(args.port)
 path=ROOT/'runtime/instance.json';path.write_text(json.dumps(server.instance),encoding='utf-8')
 try:server.serve_forever()
 finally:
  server.lifecycle_finished=True;server.server_close()
  try:
   if json.loads(path.read_text())['pid']==os.getpid():path.unlink()
  except (OSError,ValueError,KeyError):pass
