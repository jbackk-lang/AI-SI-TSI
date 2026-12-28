from pathlib import Path
import http.cookiejar,json,urllib.request
W=Path(__file__).resolve().parent;R=W/'lexicon-deployment-20261025';URL='http://127.0.0.1:8791'
client=urllib.request.build_opener(urllib.request.HTTPCookieProcessor(http.cookiejar.CookieJar()))
with client.open(URL+'/api/status',timeout=10):pass
rows=[]
for text in ['Co oznacza glipgal?','Glipgal to lokalna nazwa przycisku startowego.','Co oznacza glipgal?']:
 request=urllib.request.Request(URL+'/api/message',data=json.dumps(dict(mode='auto',text=text,response_language='pl')).encode(),headers={'Content-Type':'application/json','Origin':URL})
 with client.open(request,timeout=90) as response:reply=json.load(response)
 row=dict(user=text,answer=reply['answer'],status=reply['status'],word_clarification=reply.get('word_clarification'));rows.append(row);print(json.dumps(row,ensure_ascii=False),flush=True)
(R/'conversation-before.json').write_text(json.dumps(rows,ensure_ascii=False,indent=2),encoding='utf-8')
