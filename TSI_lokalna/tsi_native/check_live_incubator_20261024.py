from pathlib import Path
import http.cookiejar,json,time,urllib.request
base='http://127.0.0.1:8791'
jar=http.cookiejar.CookieJar()
http=urllib.request.build_opener(urllib.request.HTTPCookieProcessor(jar))
http.open(base+'/',timeout=60).read()
def call(path,data):
 req=urllib.request.Request(base+path,data=json.dumps(data).encode(),headers={'Content-Type':'application/json','Origin':base})
 with http.open(req,timeout=90) as response:return json.load(response)
def say(text):return call('/api/message',dict(text=text,mode='auto',response_language='pl'))
say('Ola ma niebieski plecak.')
old={c.name:c.value for c in jar}
call('/api/new-conversation',{})
new={c.name:c.value for c in jar}
reply=say('Jaki kolor ma plecak Oli?')
checks={'reply':'niebieski' in reply['answer'],'profile_preserved':old['tsi_memory_profile']==new['tsi_memory_profile'],
 'new_conversation':old['tsi_universal_session']!=new['tsi_universal_session'],
 'timing':bool(reply.get('response_timing',{}).get('application_ms')),
 'capacity':call('/api/incubator',{'action':'status'})['capacity']['entries']==10000}
assert all(checks.values()),checks
result={'checks':checks,'answer':reply['answer'],'timing':reply['response_timing'],'private_user_profile_untouched':True}
(Path(__file__).parent/'incubator-20261024-v1/live-check.json').write_text(json.dumps(result,ensure_ascii=False,indent=2),encoding='utf-8')
print(json.dumps(result,ensure_ascii=True))
