"""End-to-end HTTP checks and comparable response timings on synthetic profiles."""
from pathlib import Path
import http.cookiejar,json,math,statistics,time,urllib.error,urllib.request,uuid
W=Path(__file__).resolve().parent;R=W/'incubator-20261024-v1';checks=[];samples=[]
class Client:
 def __init__(self,port):
  self.base=f'http://127.0.0.1:{port}';self.jar=http.cookiejar.CookieJar();self.http=urllib.request.build_opener(urllib.request.HTTPCookieProcessor(self.jar))
  self.http.open(self.base+'/',timeout=30).read()
 def call(self,path,data):
  request=urllib.request.Request(self.base+path,data=json.dumps(data).encode(),headers={'Content-Type':'application/json','Origin':self.base})
  start=time.perf_counter()
  with self.http.open(request,timeout=60) as response:result=json.load(response)
  return result,round((time.perf_counter()-start)*1000,3)
 def say(self,text):return self.call('/api/message',dict(mode='auto',text=text,response_language='pl'))
 def memory(self,**data):return self.call('/api/incubator',data)[0]
 def new(self):return self.call('/api/new-conversation',{})[0]
 def cookies(self):return {c.name:c.value for c in self.jar}
def check(name,condition):
 (R/'http-progress.json').write_text(json.dumps(dict(checks=checks,samples=samples,last_check=name,passed=bool(condition)),ensure_ascii=False,indent=2),encoding='utf-8')
 assert condition,name
 checks.append(name)
cases=[('Ola ma niebieski plecak.','Jaki kolor ma plecak Oli?','niebieski'),
       ('Ewa ma czerwony plecak.','Jaki kolor ma plecak Ewy?','czerwony'),
       ('Mój klucz leży na biurku.','Gdzie leży mój klucz?','biurku')]
for label,port in [('before',8870),('after',8871)]:
 for index,(source,question,expected) in enumerate(cases):
  client=Client(port);client.say(source);old=client.cookies();client.new();new=client.cookies()
  if label=='after':
   session=lambda c:next(v for k,v in c.items() if k.endswith('_universal_session'))
   profile=lambda c:next(v for k,v in c.items() if k.endswith('_memory_profile'))
   check(f'new_chat_profile_persistence_{index}',session(old)!=session(new) and profile(old)==profile(new))
  for repetition in range(5):
   reply,elapsed=client.say(question)
   item=dict(variant=label,case=index,repetition=repetition,total_ms=elapsed,
             server_ms=reply.get('response_timing',{}).get('server_ms'),
             memory_ms=reply.get('memory_incubator',{}).get('elapsed_ms'),answer=reply['answer'],
             correct=expected in reply['answer'].casefold(),method=reply.get('answer_method'))
   samples.append(item)
  if label=='after':check(f'persisted_recall_{index}',all(s['correct'] for s in samples if s['variant']==label and s['case']==index))
client=Client(8871)
client.say('Ola ma niebieski plecak.');client.say('Ola ma czerwony plecak.');client.new()
reply,_=client.say('Jaki kolor ma plecak Oli?')
check('conflict_does_not_pick_latest_silently',reply['status']=='needs_clarification' and len(reply.get('memory_conflicts',[]))==2)
status=client.memory(action='status');red=next(r for r in status['records'] if 'czerwony' in r['source'])
client.memory(action='approve',id=red['id']);reply,_=client.say('Jaki kolor ma plecak Oli?')
check('approved_correction_used','czerwony' in reply['answer'] and 'niebieski' not in reply['answer'])
client.memory(action='forget',id=red['id']);client.memory(action='undo',count=1)
check('undo_restores_recall','czerwony' in client.say('Jaki kolor ma plecak Oli?')[0]['answer'])
client.memory(action='enabled',enabled=False);before=client.memory(action='status')['capacity']['used_entries']
client.say('Anna ma zielony plecak.');after=client.memory(action='status')['capacity']['used_entries']
check('pause_stops_persistent_writes',before==after)
reply,_=client.say('Jaki kolor ma plecak Oli?');check('pause_stops_incubator_recall',reply.get('status')!='memory_recall')
client.memory(action='enabled',enabled=True)
check('resume_recalls_preserved_memory','czerwony' in client.say('Jaki kolor ma plecak Oli?')[0]['answer'])
client.say('Ola ma żółty zeszyt.');status=client.memory(action='status')
check('automatic_topic_partition',len(status['topics'])>=2)
bag=next(t for t in status['topics'] if 'plecak' in t['label'])
topic=client.memory(action='status',topic=bag['topic'])
check('related_topics_not_isolated',bool(topic.get('related_topics')))
reply,_=client.say('Co ma Ola?')
check('cross_topic_relational_recall','plecak' in reply['answer'] and 'zeszyt' in reply['answer'])
client.memory(action='focus',topic=bag['topic'])
client.memory(action='close',topic=bag['topic'])
reply,_=client.say('Jaki kolor ma plecak Oli?')
check('closed_context_not_reused',reply.get('status')!='memory_recall' and not reply.get('memory_evidence'))
client.memory(action='focus',topic=bag['topic'])
check('explicit_reopen_recalls','czerwony' in client.say('Jaki kolor ma plecak Oli?')[0]['answer'])
foreign=Client(8871);reply,_=foreign.say('Jaki kolor ma plecak Oli?')
check('browser_profiles_do_not_leak',reply.get('status')!='memory_recall' and not reply.get('memory_evidence'))
reply,_=client.say('Dodaj 2 do 8')
check('calculation_not_replaced_by_memory','10' in reply['answer'] and reply.get('status')!='memory_recall')
try:
 request=urllib.request.Request(client.base+'/api/incubator',data=b'{}',headers={'Content-Type':'application/json'})
 client.http.open(request,timeout=15)
except urllib.error.HTTPError as error:check('same_origin_guard_retained',error.code==403)
else:raise AssertionError('Missing origin accepted')
summary={}
for variant in ('before','after'):
 values=[s['total_ms'] for s in samples if s['variant']==variant]
 summary[variant]=dict(samples=len(values),correct=sum(s['correct'] for s in samples if s['variant']==variant),
   median_ms=round(statistics.median(values),3),p95_ms=round(sorted(values)[math.ceil(.95*len(values))-1],3),
   minimum_ms=min(values),maximum_ms=max(values))
result=dict(checks_correct=len(checks),checks_total=len(checks),checks=checks,timings=summary,samples=samples,
  scope='End-to-end local HTTP request, including existing application routing, memory, JSON and network; excludes browser rendering',
  baseline='Unchanged deployed application coordinator in an isolated test server',
  no_private_user_memory_used=True)
(R/'http-checks.json').write_text(json.dumps(result,ensure_ascii=False,indent=2),encoding='utf-8')
print(json.dumps({k:v for k,v in result.items() if k not in ('samples','checks')},ensure_ascii=False),flush=True)
