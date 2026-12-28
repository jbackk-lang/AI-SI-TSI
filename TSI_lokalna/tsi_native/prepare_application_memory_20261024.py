from pathlib import Path
import ast,shutil
W=Path(__file__).resolve().parent;S=W/'application-memory-20261024';S.mkdir(exist_ok=True)
for name in ('TSI-MUZ','TSI-math-validator-5'):
 source=Path('C:/Users/jback/Downloads/a')/name;target=S/name;target.mkdir(exist_ok=True)
 for filename in ('application_dialogue_client.py','application_dialogue_worker.py'):
  shutil.copy2(W/filename,target/filename)
 gateway=(source/'application_tsi_gateway.py').read_text(encoding='utf-8')
 gateway=gateway.replace('def run(self,request,context=None):','def run(self,request,context=None,memory_profile="local"):')
 anchor='  with self.lock:\n   if self.core is None:'
 early='''  with self.lock:
   operation=request.get('operation','text')
   if operation in ('text','memory','new_conversation'):
    if operation=='text':
     if not isinstance(request.get('text'),str) or not 1<=len(request['text'].strip())<=12000:raise ValueError('Podaj polecenie do 12000 znaków.')
     if request.get('language','pl') not in ('pl','en'):raise ValueError('Nieznany język.')
    from application_dialogue_client import ApplicationDialogue
    if not hasattr(self,'dialogue'):self.dialogue=ApplicationDialogue(self.root)
    payload=request.get('params',{}) if operation=='memory' else request
    result=self.dialogue.request(operation,payload,memory_profile)
    return {'schema':'tsi.application/1','application':self.application,'operation':operation,'response':result,'connection':self.status(),'execution_scope':'TSI dialogue with application-local persistent source memory'}
   if self.core is None:'''
 assert anchor in gateway;gateway=gateway.replace(anchor,early,1)
 gateway=gateway.replace("'dialogue_generator_deployed':False", "'dialogue_generator_deployed':False,'dialogue_service':'TSI/native-application','persistent_memory':'application-local','memory_operations':['status','focus','sleep','close','approve','reject','forget','undo','enabled','export','clear']")
 ast.parse(gateway);(target/'application_tsi_gateway.py').write_text(gateway,encoding='utf-8')
 server=(source/'dashboard_server.py').read_text(encoding='utf-8')
 helpers='''
def application_memory_profile(handler):
 from http.cookies import SimpleCookie
 import re,secrets
 cookies=SimpleCookie()
 try:cookies.load(handler.headers.get('Cookie',''))
 except Exception:pass
 name='tsi_APPLICATION_memory'
 value=cookies[name].value if name in cookies else ''
 if not re.fullmatch(r'[a-f0-9]{48}',value):
  value=secrets.token_hex(24)
  handler.memory_cookie=name+'='+value+'; HttpOnly; SameSite=Strict; Path=/; Max-Age=31536000'
 return value

'''.replace('APPLICATION','muz' if name=='TSI-MUZ' else 'validator')
 if name=='TSI-MUZ':
  anchor='def main():';assert anchor in server;server=server.replace(anchor,helpers+anchor,1)
  server=server.replace('            self.end_headers()','            if getattr(self,"memory_cookie",None):self.send_header("Set-Cookie",self.memory_cookie)\n            self.end_headers()',1)
  old='result = app.tsi.run(data, {"records": state["records"], "categories": state["categories"]})'
  new='''if self.headers.get("Origin") != f"http://127.0.0.1:{self.server.server_port}":
                        return self.respond(403, '{"error":"Obce pochodzenie"}')
                    result = app.tsi.run(data, {"records": state["records"], "categories": state["categories"]}, memory_profile=application_memory_profile(self))'''
  assert old in server;server=server.replace(old,new,1)
 else:
  anchor='class Handler(BaseHTTPRequestHandler):';server=server.replace(anchor,helpers+anchor,1)
  server=server.replace('self.end_headers();self.wfile.write(payload)',"self.send_header('Set-Cookie',self.memory_cookie) if getattr(self,'memory_cookie',None) else None;self.end_headers();self.wfile.write(payload)",1)
  old="if self.path=='/api/tsi':self.respond(200,TSI_APPLICATION.run(data));return"
  new="""if self.path=='/api/tsi':
    if origin!=expected:self.respond(403,dict(error='Niedozwolone pochodzenie żądania.'));return
    self.respond(200,TSI_APPLICATION.run(data,memory_profile=application_memory_profile(self)));return"""
  assert old in server;server=server.replace(old,new,1)
 ast.parse(server);(target/'dashboard_server.py').write_text(server,encoding='utf-8')
 panel=(W/'application_memory_panel.html').read_text(encoding='utf-8')
 for page in (source/'dashboard').glob('*.html'):
  text=page.read_text(encoding='utf-8')
  if '</body>' not in text:continue
  assert 'id="tsi-application-dialogue"' not in text
  destination=target/'dashboard'/page.name;destination.parent.mkdir(exist_ok=True)
  destination.write_text(text.replace('</body>',panel+'\n</body>',1),encoding='utf-8')
 print(name+': przygotowano rozmowę, pamięć i osobne profile; istniejące operacje dziedzinowe zachowane.')
