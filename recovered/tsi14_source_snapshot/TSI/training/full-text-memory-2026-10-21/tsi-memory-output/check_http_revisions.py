from pathlib import Path
import urllib.request,http.cookiejar,json,time
url='http://127.0.0.1:8791';opener=urllib.request.build_opener(urllib.request.HTTPCookieProcessor(http.cookiejar.CookieJar()))
for _ in range(50):
 try:
  with opener.open(url+'/api/status',timeout=2) as r: status=json.load(r)
  break
 except OSError:time.sleep(.2)
def post(path,data):
 req=urllib.request.Request(url+path,data=json.dumps(data,ensure_ascii=False).encode(),headers={'Content-Type':'application/json','Origin':url})
 with opener.open(req,timeout=90) as response:return json.load(response)
post('/api/new-conversation',{})
results=[]
for text in ['Przeczytaj: Anna ma klucz.','Przeczytaj: Dorota ma parasol.','Zamień parasol na bilet','Co ma Dorota?','Cofnij','Co ma Dorota?','Co ma Anna?']:
 r=post('/api/message',{'text':text,'mode':'auto','use_material':False,'response_language':'pl'});results.append({'request':text,'status':r.get('status'),'answer':r.get('answer')});print(json.dumps(results[-1],ensure_ascii=True),flush=True)
material=post('/api/material',{'action':'status'})
report={'results':results,'active_sources':len(material.get('sources',[])),'characters':material.get('characters'),'first_source_retrieved':'klucz' in (results[-1]['answer'] or '').casefold()}
Path('work/tsi-memory-output/http-revision-check.json').write_text(json.dumps(report,ensure_ascii=False,indent=2),encoding='utf-8');print(json.dumps(report,ensure_ascii=True),flush=True)
assert report['active_sources']==2
assert report['first_source_retrieved']
assert 'bilet' in results[3]['answer'].casefold()
assert 'parasol' in results[5]['answer'].casefold()
