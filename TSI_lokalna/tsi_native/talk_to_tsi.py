from pathlib import Path
import json,urllib.request,http.cookiejar,sys
W=Path(__file__).parent;state=W/'tsi-conversation-cookie.txt';jar=http.cookiejar.MozillaCookieJar(str(state))
if state.exists():jar.load(ignore_discard=True)
client=urllib.request.build_opener(urllib.request.HTTPCookieProcessor(jar));url='http://127.0.0.1:8791'
text=sys.argv[1];language=sys.argv[2] if len(sys.argv)>2 else 'pl'
req=urllib.request.Request(url+'/api/message',data=json.dumps({'text':text,'mode':'auto','response_language':language,'use_material':False,'integration_test':'agent-led-conversation'}).encode(),headers={'Content-Type':'application/json','Origin':url})
with client.open(req,timeout=150) as r:result=json.load(r)
jar.save(ignore_discard=True)
entry={'user':text,'assistant':result.get('answer'),'status':result.get('status'),'understanding':result.get('understanding'),'sources':result.get('sources'),'request':result.get('knowledge_request')}
with (W/'tsi-led-conversation.jsonl').open('a',encoding='utf-8') as f:f.write(json.dumps(entry,ensure_ascii=False)+'\n')
print(json.dumps(entry,ensure_ascii=False))
