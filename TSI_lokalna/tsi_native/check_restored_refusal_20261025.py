from pathlib import Path
import http.cookiejar,json,urllib.request
W=Path(__file__).resolve().parent;R=W/'refusal-audit-20261025';URL='http://127.0.0.1:8791'
client=urllib.request.build_opener(urllib.request.HTTPCookieProcessor(http.cookiejar.CookieJar()))
with client.open(URL+'/api/status',timeout=10) as response:state=json.load(response)
assert not state['truth_readout']['enabled']
request=urllib.request.Request(URL+'/api/message',data=json.dumps(dict(mode='auto',text='Kiedy odbędzie się spotkanie?',response_language='pl')).encode(),headers={'Content-Type':'application/json','Origin':URL})
with client.open(request,timeout=120) as response:reply=json.load(response)
assert reply['status']=='needs_clarification' and not reply.get('truth_readout',{}).get('used'),reply
with client.open(URL+'/api/status',timeout=10) as response:state=json.load(response)
assert not state['truth_readout']['enabled'] and not state['truth_readout']['loaded']
result=dict(answer=reply['answer'],status=reply['status'],dialogue=reply.get('dialogue'),truth_readout_enabled=False,truth_worker_loaded=False)
(R/'restored-live-check.json').write_text(json.dumps(result,ensure_ascii=False,indent=2),encoding='utf-8');print(json.dumps(result,ensure_ascii=False))
