import json,time,urllib.request
from pathlib import Path
W=Path(__file__).resolve().parent
def call(port,path,data=None):
    request=urllib.request.Request(f'http://127.0.0.1:{port}'+path,data=None if data is None else json.dumps(data).encode(),headers={'Content-Type':'application/json','Origin':f'http://127.0.0.1:{port}'})
    with urllib.request.urlopen(request,timeout=180) as r:return json.load(r)
result={}
for port in [8795,8796]:
    for attempt in range(30):
        try:status=call(port,'/api/tsi/status');break
        except OSError:
            if attempt==29:raise
            time.sleep(1)
    assert status['active_cores']==[2],status
    result[str(port)]={'active_cores':status['active_cores'],'mode':status['inference_mode']}
geo=call(8795,'/api/foundations',{'action':'geometry_teacher','shape':'rectangle','goal':'area','unit':'cm','data':{'a':'4','b':'3'},'mode':'advanced'})
assert geo['exact']=='12'
result['geometry']={'exact':geo['exact'],'tsi':geo.get('tsi')}
integral=call(8795,'/api/academic',{'task':'integral','expression':'x^2','mode':'definite','lower':'0','upper':'3'})
assert integral['result']=='9'
result['integral']='9'
(W/'single-half-live-20261023.json').write_text(json.dumps(result,ensure_ascii=False,indent=2),encoding='utf-8')
print(json.dumps(result,ensure_ascii=False),flush=True)
