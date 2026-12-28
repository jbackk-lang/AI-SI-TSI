from pathlib import Path
import shutil,datetime,ast
w=Path(__file__).resolve().parent
for name,kind in [('TSI-MUZ','muz'),('TSI-math-validator-5','math-validator')]:
 root=Path('C:/Users/jback/Downloads/a')/name;p=root/'dashboard_server.py';s=p.read_text(encoding='utf-8')
 if '/api/tsi/status' in s:raise RuntimeError('Already installed')
 backup=root/'backups'/('before-tsi-gateway-'+datetime.datetime.now().strftime('%Y%m%d-%H%M%S'));backup.mkdir(parents=True)
 shutil.copy2(p,backup/p.name)
 shutil.copy2(w/'application_tsi_gateway.py',root/'application_tsi_gateway.py')
 if kind=='muz':
  s=s.replace('    stop = threading.Event()',"    stop = threading.Event()")
  s=s.replace('            if self.path == "/api/health":','            if self.path == "/api/tsi/status":\n                self.respond(200, json.dumps(app.tsi.status()))\n            elif self.path == "/api/health":')
  s=s.replace('                if self.path == "/api/scan":','                if self.path == "/api/tsi":\n                    state = app.snapshot()\n                    result = app.tsi.run(data, {"records": state["records"], "categories": state["categories"]})\n                elif self.path == "/api/scan":')
  s=s.replace('        self.pending_import = None',"        self.pending_import = None\n        from application_tsi_gateway import ApplicationTSI\n        self.tsi = ApplicationTSI(Path(__file__).parent, 'muz')",1)
  s=s.replace('                overdue = sorted',"                try:\n                    self.state['tsi_analysis'] = self.tsi.run({'operation':'budget'}, {'records':self.state['records'],'categories':self.state['categories']})\n                except (ValueError, TypeError) as error:\n                    self.state['tsi_analysis'] = {'status':'needs_data','error':str(error)}\n                overdue = sorted",1)
 else:
  s=s.replace('class Handler(BaseHTTPRequestHandler):',"from application_tsi_gateway import ApplicationTSI\nTSI_APPLICATION = ApplicationTSI(ROOT, 'math-validator', academic_executor=academic)\n\nclass Handler(BaseHTTPRequestHandler):")
  s=s.replace(' def do_GET(self):'," def do_GET(self):\n  if self.path=='/api/tsi/status':self.respond(200,TSI_APPLICATION.status());return")
  s=s.replace("if self.path not in ('/api/equation-import'", "if self.path not in ('/api/tsi','/api/equation-import'")
  s=s.replace("   if self.path.startswith('/api/admin/'):","   if self.path=='/api/tsi':self.respond(200,TSI_APPLICATION.run(data));return\n   if self.path.startswith('/api/admin'):")
 if kind=='math-validator':
  s=s.replace("result=academic(data) if self.path=='/api/academic' else story(data) if self.path=='/api/story' else solve(data)","result=TSI_APPLICATION.run({'operation':'academic','params':data})['response']['result'] if self.path=='/api/academic' else story(data) if self.path=='/api/story' else solve(data)")
 ast.parse(s);p.write_text(s,encoding='utf-8');print(name+': gateway installed with backup')
