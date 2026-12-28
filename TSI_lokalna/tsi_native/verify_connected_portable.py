from pathlib import Path
import sys,subprocess,json,time,urllib.request,urllib.error,os
ROOT=Path(sys.argv[1]).resolve();NAME=sys.argv[2];PY=ROOT/'python/python.exe';APP=ROOT/'app'
for _dependency_wait in range(180):
 if (ROOT/'DEPENDENCIES_READY.json').exists():break
 time.sleep(10)
else:raise RuntimeError('Document dependencies were not prepared')
if NAME=='TSI-MUZ':
 for _feature_wait in range(180):
  if (ROOT/'MUZ_FEATURE_READY.json').exists():break
  time.sleep(10)
 else:raise RuntimeError('Updated MUZ feature has not been synchronized')
env=dict(os.environ,PYTHONNOUSERSITE='1',PYTHONUTF8='1',HF_HUB_OFFLINE='1',TRANSFORMERS_OFFLINE='1',HF_HUB_DISABLE_TELEMETRY='1',TSI_WORKER_TIMEOUT='90',OMP_NUM_THREADS='1',MKL_NUM_THREADS='1')
for key in ('PYTHONHOME','PYTHONPATH'):env.pop(key,None)
def call(port,path,params=None):
 request=urllib.request.Request(f'http://127.0.0.1:{port}'+path,data=None if params is None else json.dumps(params).encode(),headers={'Content-Type':'application/json','Origin':f'http://127.0.0.1:{port}'})
 with urllib.request.urlopen(request,timeout=180) as response:return json.load(response)
checks=[]
probe="import sys,json;from pathlib import Path;import torch,sympy,tokenizers,pypdf,pdfplumber,reportlab,PIL,scipy,matplotlib;root=Path(sys.argv[1]).resolve();mods=[torch,sympy,tokenizers,pypdf,pdfplumber,reportlab,PIL,scipy,matplotlib];assert Path(sys.prefix).resolve().is_relative_to(root);assert all(Path(m.__file__).resolve().is_relative_to(root) for m in mods);print(json.dumps({'python':sys.version.split()[0],'torch':torch.__version__,'sympy':sympy.__version__,'tokenizers':tokenizers.__version__,'document_libraries_present':True,'dependencies_inside_package':True}))"
proc=subprocess.run([str(PY),'-E','-s','-B','-c',probe,str(ROOT)],cwd=ROOT,env=env,capture_output=True,text=True,encoding='utf-8',timeout=600,check=True)
libraries=json.loads(proc.stdout);checks.append(dict(test='standalone_python_and_libraries',passed=True));print(json.dumps(libraries),flush=True)
config=json.loads((APP/'tsi_math_service.json').read_text(encoding='utf-8'));target=(APP/config['root']).resolve();assert target.is_relative_to(ROOT) and (target/'worker.py').exists()
checks.append(dict(test='shared_tsi_inside_package',passed=True))
args=[str(PY),'-E','-s','-B',str(ROOT/'portable_launcher.py'),'--no-browser']
if NAME=='TSI-math-validator-5':args+=['--port','18997'];port=18997
else:port=None
launcher=subprocess.Popen(args,cwd=ROOT,env=env,stdout=subprocess.PIPE,stderr=subprocess.STDOUT,text=True,encoding='utf-8')
try:
 for _ in range(180):
  if NAME=='TSI-MUZ' and (APP/'runtime/portable-muz.json').exists():port=json.loads((APP/'runtime/portable-muz.json').read_text())['port']
  try:
   if port:connection=call(port,'/api/tsi/status');break
  except (OSError,ValueError):pass
  if launcher.poll() is not None and (NAME!='TSI-MUZ' or launcher.returncode):raise RuntimeError(launcher.stdout.read())
  time.sleep(1)
 else:raise RuntimeError('Portable startup failed')
 assert connection['status']=='connected';checks.append(dict(test='start_bat_equivalent_and_tsi_connection',passed=True))
 if NAME=='TSI-math-validator-5':
  equation=call(port,'/api/run',dict(instruction='rozwiąż',expression='x-8=0'));assert equation['solutions']==['8'];checks.append(dict(test='equation',passed=True))
  integral=call(port,'/api/academic',dict(task='integral',expression='x^2',mode='definite',lower='0',upper='3'));assert integral['result']=='9';checks.append(dict(test='integral',passed=True))
  geo=call(port,'/api/foundations',dict(action='geometry_teacher',shape='rectangle',goal='area',unit='cm',data=dict(a='4',b='3'),mode='advanced'));assert geo['exact']=='12' and geo['tsi']['model_id']=='TSI-DUAL-TASK-V3-5f8069b8';checks.append(dict(test='geometry_and_active_dual_neural_head',passed=True))
  story=call(port,'/api/story',dict(description='Dwie liczby mają sumę 13 i iloczyn 40.'));assert sorted(story['algebraic_roots'])==['5','8'] and story['validator_agrees'];checks.append(dict(test='story_and_substitution',passed=True))
 else:
  from datetime import date
  empty=call(port,'/api/scan',{});assert empty['tsi_analysis']['status']=='needs_data';checks.append(dict(test='empty_budget_requires_data',passed=True))
  expense=dict(date=date.today().isoformat(),amount='25.00',counterparty='Portable test',category='Test',request_id='portable-smoke-expense')
  first=call(port,'/api/expense',expense);second=call(port,'/api/expense',expense)
  assert len(first['records'])==len(second['records'])==1
  assert second['tsi_analysis']['response']['result']['status']=='needs_data';checks.append(dict(test='expense_idempotency_and_tsi_budget',passed=True))
finally:
 stop=subprocess.run([str(PY),'-E','-s','-B',str(ROOT/'portable_launcher.py'),'--stop'],cwd=ROOT,env=env,capture_output=True,text=True,encoding='utf-8',timeout=40)
 if NAME=='TSI-math-validator-5':
  try:launcher.wait(timeout=30)
  except subprocess.TimeoutExpired:launcher.kill();raise RuntimeError('Portable did not stop')
 if stop.returncode:raise RuntimeError('Stop launcher failed: '+stop.stdout+stop.stderr)
checks.append(dict(test='stop_own_portable_server',passed=True))
ocr=bool(list(ROOT.rglob('tesseract.exe')))
report=dict(version='2026.10.23',application=NAME,status='passed',checks=checks,libraries=libraries,ocr_engine_bundled=ocr,ocr_backend='Windows OCR',ocr_requires_system_language_pack=True,new_free_language_weights_deployed=False,notes=['Image OCR uses Windows OCR and requires an available system language pack; Tesseract is not used.','Browser UI has not been visually re-tested during this packaging run.'])
(ROOT/'PORTABLE_VERIFICATION.json').write_text(json.dumps(report,ensure_ascii=False,indent=2),encoding='utf-8');print(json.dumps(report,ensure_ascii=False),flush=True)
