from pathlib import Path
import http.cookiejar,json,time,urllib.request
R=Path(__file__).resolve().parent/'truth-deployment-20261025';URL='http://127.0.0.1:8791'
client=urllib.request.build_opener(urllib.request.HTTPCookieProcessor(http.cookiejar.CookieJar()))
with client.open(URL+'/api/status',timeout=10) as response:state=json.load(response)
assert state['truth_readout']['enabled']
def post(path,data):
 request=urllib.request.Request(URL+path,data=json.dumps(data,ensure_ascii=False).encode('utf-8'),headers={'Content-Type':'application/json','Origin':URL})
 with client.open(request,timeout=120) as response:return json.load(response)
source='W notatce zapisano, że Ewa może mieć zielony plecak.'
post('/api/message',dict(mode='auto',text=source,response_language='pl'))
memory=post('/api/incubator',dict(action='status'));entry=next(r for r in memory['records'] if r['source']==source)
post('/api/incubator',dict(action='focus',topic=entry['topic']))
rows=[]
for language,expected in [('pl','Potrzebuję potwierdzenia tej informacji.'),('en','I need confirmation of this information.')]:
 started=time.monotonic();reply=post('/api/message',dict(mode='auto',text='Jaki kolor ma plecak Ewy?',response_language=language))
 assert reply['answer']==expected and reply['truth_readout']['used'] and reply['truth_readout']['status']=='U',reply
 rows.append(dict(language=language,answer=reply['answer'],seconds=round(time.monotonic()-started,3)));print(json.dumps(rows[-1],ensure_ascii=False),flush=True)
(R/'live-unknown-checks.json').write_text(json.dumps(dict(passed=2,total=2,answers=rows,production_changed=True),ensure_ascii=False,indent=2),encoding='utf-8')
