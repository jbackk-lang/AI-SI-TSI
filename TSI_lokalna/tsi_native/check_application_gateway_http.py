from pathlib import Path
import subprocess,sys,tempfile,time,urllib.request,urllib.error,json,os
out=[]
def call(port,path,payload=None):
 data=None if payload is None else json.dumps(payload).encode()
 req=urllib.request.Request(f'http://127.0.0.1:{port}'+path,data=data,headers={'Content-Type':'application/json','Origin':f'http://127.0.0.1:{port}'})
 try:
  with urllib.request.urlopen(req,timeout=120) as r:return json.load(r)
 except urllib.error.HTTPError as e:raise RuntimeError(e.read().decode('utf-8')) from e
for name,port in [('TSI-MUZ',18896),('TSI-math-validator-5',18895)]:
 root=Path('C:/Users/jback/Downloads/a')/name
 with tempfile.TemporaryDirectory(prefix='tsi-http-') as folder:
  args=[sys.executable,'-X','utf8','-B','dashboard_server.py','--port',str(port)]
  if name=='TSI-MUZ':args+=['--data-dir',folder]
  proc=subprocess.Popen(args,cwd=root,stdout=subprocess.DEVNULL,stderr=subprocess.PIPE,env=dict(os.environ,TSI_WORKER_TIMEOUT='90'))
  try:
   for _ in range(90):
    if proc.poll() is not None:raise RuntimeError(proc.stderr.read().decode('utf-8',errors='replace'))
    try:status=call(port,'/api/tsi/status');break
    except OSError:time.sleep(1)
   else:raise RuntimeError('Server startup timeout')
   if name=='TSI-MUZ':
    empty=call(port,'/api/scan',{});assert empty['tsi_analysis']['status']=='needs_data'
    from datetime import date
    response=call(port,'/api/expense',{'date':date.today().isoformat(),'amount':'25.00','counterparty':'Test','category':'Test','request_id':'isolated-http-1'})
    assert len(response['records'])==1
    analysis=response['tsi_analysis'];assert 'response' in analysis,analysis
    assert analysis['response']['result']['status']=='needs_data',analysis
    record={'app':name,'empty':'needs_data','actual_expense_analysis':analysis['response']['result']['status'],'missing':analysis['response']['result']['missing_data'],'connection':analysis['connection']}
   else:
    response=call(port,'/api/academic',{'task':'integral','expression':'x^2','mode':'definite','lower':'0','upper':'3'})
    assert response['result']=='9',response
    eq=call(port,'/api/run',{'instruction':'rozwiąż','expression':'x-8=0'})
    assert eq['solutions']==['8'] and eq['_tsi_connection']['operation']=='solve',eq
    geo=call(port,'/api/foundations',{'action':'geometry_teacher','shape':'rectangle','goal':'area','unit':'cm','data':{'a':'4','b':'3'}})
    assert geo['exact']=='12' and geo['_tsi_connection']['operation']=='foundations',geo
    record={'app':name,'integral':response['result'],'equation':eq['solutions'],'geometry':geo['exact'],'connection':call(port,'/api/tsi/status')}
   out.append(record);print(json.dumps(record,ensure_ascii=False),flush=True)
  finally:
   proc.terminate()
   try:proc.wait(timeout=10)
   except subprocess.TimeoutExpired:proc.kill();proc.wait()
Path(__file__).with_name('application-gateway-http-report.json').write_text(json.dumps(out,ensure_ascii=False,indent=2),encoding='utf-8')
