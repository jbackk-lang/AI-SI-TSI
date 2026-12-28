from pathlib import Path
import sys,subprocess,json,urllib.request,urllib.error,time,os
W=Path(__file__).resolve().parent;ROOT=Path((str(__import__('pathlib').Path(__file__).resolve().parents[1] / 'app')));phase=sys.argv[1];port=18895
def call(path,data=None):
 req=urllib.request.Request(f'http://127.0.0.1:{port}'+path,data=None if data is None else json.dumps(data).encode(),headers={'Content-Type':'application/json','Origin':f'http://127.0.0.1:{port}'})
 try:
  with urllib.request.urlopen(req,timeout=120) as response:return response.status,json.load(response)
 except urllib.error.HTTPError as e:return e.code,json.load(e)
proc=subprocess.Popen([sys.executable,'-X','utf8','-B','dashboard_server.py','--port',str(port)],cwd=ROOT,stdout=subprocess.DEVNULL,stderr=subprocess.PIPE,env=dict(os.environ,TSI_WORKER_TIMEOUT='90',OMP_NUM_THREADS='1',MKL_NUM_THREADS='1'))
results=[]
try:
 for _ in range(90):
  if proc.poll() is not None:raise RuntimeError(proc.stderr.read().decode(errors='replace'))
  try:status,connection=call('/api/tsi/status');break
  except OSError:time.sleep(1)
 else:raise RuntimeError('Startup timeout')
 tests=[
  ('equation','/api/run',dict(instruction='rozwiąż',expression='x-8=0')),
  ('integral','/api/academic',dict(task='integral',expression='x^2',mode='definite',lower='0',upper='3')),
  ('geometry','/api/foundations',dict(action='geometry_teacher',shape='rectangle',goal='area',unit='cm',data=dict(a='4',b='3'))),
  ('story','/api/story',dict(description='Dwie liczby mają sumę 13 i iloczyn 40.')),
  ('malformed','/api/academic',dict(task='integral',expression='(x+1',mode='definite',lower='0',upper='3')),
 ]
 if phase=='after':tests.insert(0,('language','/api/tsi',dict(operation='text',text='Ola ma niebieski plecak. Spotkanie jest o 19. Jakiego koloru jest plecak Oli?',language='pl')))
 for name,path,payload in tests:
  start=time.monotonic();status,response=call(path,payload)
  ok=(status==200 and response.get('solutions')==['8']) if name=='equation' else (status==200 and response.get('result')=='9') if name=='integral' else (status==200 and response.get('exact')=='12') if name=='geometry' else (status==400) if name=='malformed' else (status==200 and 'niebieski' in response.get('response',{}).get('answer','') and response.get('response',{}).get('model_id','').startswith('TSI-NATIVE-')) if name=='language' else status==200
  record=dict(name=name,http=status,passed=ok,seconds=round(time.monotonic()-start,3),response=response);results.append(record);print(json.dumps(dict(name=name,http=status,passed=ok),ensure_ascii=False),flush=True)
  (W/f'validator-language-compat-{phase}.json').write_text(json.dumps(dict(connection=connection,tests=results),ensure_ascii=False,indent=2),encoding='utf-8')
finally:
 proc.terminate()
 try:proc.wait(timeout=10)
 except subprocess.TimeoutExpired:proc.kill();proc.wait()
if not all(r['passed'] for r in results):raise RuntimeError('Compatibility check failed; inspect report')
