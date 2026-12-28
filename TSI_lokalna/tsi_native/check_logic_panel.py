import sys,json,threading,urllib.request,http.cookiejar
from pathlib import Path
ROOT=Path((str(__import__('pathlib').Path(__file__).resolve().parents[1] / 'tsi_general')));sys.path.insert(0,str(ROOT))
from server import make_server
s=make_server(0,ROOT);threading.Thread(target=s.serve_forever,daemon=True).start()
url=f'http://127.0.0.1:{s.server_port}'
c=urllib.request.build_opener(urllib.request.HTTPCookieProcessor(http.cookiejar.CookieJar()))
cases=[('F OR F','pl','F'),('F AND U','pl','F'),('F IMPLIES U','en','T'),('logika: NOT (T AND U)','pl','U'),('¬(T ∧ F) → U','en','U'),('logic: (T OR F) AND T','en','T'),('logika: T AND (F','pl',None),('logika: T: F','en',None),('logic: T. F','en',None)]
results=[]
try:
 for text,language,expected in cases:
  req=urllib.request.Request(url+'/api/message',data=json.dumps({'text':text,'mode':'auto','response_language':language}).encode(),headers={'Content-Type':'application/json','Origin':url})
  with c.open(req,timeout=120) as r:value=json.load(r)
  assert value.get('result')==expected,(text,value)
  assert 'learned_logic' in value and value['response_language']==language,value
  if expected is None:assert value['status']=='needs_clarification',value
  results.append({'input':text,'answer':value['answer'],'result':value.get('result'),'language':value['response_language']})
 # Unrelated requests must still use existing routes.
 for text in ['hej','Dodaj dwa do 8']:
  req=urllib.request.Request(url+'/api/message',data=json.dumps({'text':text,'mode':'auto','response_language':'pl'}).encode(),headers={'Content-Type':'application/json','Origin':url})
  with c.open(req,timeout=120) as r:value=json.load(r)
  assert 'learned_logic' not in value,value
  results.append({'input':text,'answer':value['answer'],'existing_route':True})
finally:s.shutdown();s.server_close()
Path(__file__).with_name('logic-panel-check.json').write_text(json.dumps(results,ensure_ascii=False,indent=2),encoding='utf-8')
print(json.dumps(results,ensure_ascii=False))
