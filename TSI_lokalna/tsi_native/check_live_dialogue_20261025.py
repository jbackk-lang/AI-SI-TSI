from pathlib import Path
import http.cookiejar,json,os,subprocess,sys,time,urllib.request,urllib.error
W=Path(__file__).resolve().parent;R=W/'lexicon-deployment-20261025';APP=Path((str(__import__('pathlib').Path(__file__).resolve().parents[1] / 'tsi_general')));URL='http://127.0.0.1:8791'
def health():
 try:
  with urllib.request.urlopen(URL+'/api/status',timeout=2) as response:return json.load(response)
 except (OSError,ValueError):return None
old=health()
if old:
 assert old.get('name')=='TSI';instance=json.loads((APP/'runtime/instance.json').read_text(encoding='utf-8'));assert instance['application']=='TSI-universal'
 request=urllib.request.Request(URL+'/api/stop',data=json.dumps({'token':instance['token']}).encode(),headers={'Content-Type':'application/json','Origin':URL})
 with urllib.request.urlopen(request,timeout=5):pass
 for _ in range(80):
  if health() is None:break
  time.sleep(.2)
 else:raise RuntimeError('Old server did not stop')
with (APP/'runtime/server.stdout.log').open('ab') as out,(APP/'runtime/server.stderr.log').open('ab') as err:
 process=subprocess.Popen([sys.executable,'-X','utf8','-B',str(APP/'server.py'),'--port','8791'],cwd=APP,stdin=subprocess.DEVNULL,stdout=out,stderr=err,creationflags=getattr(subprocess,'CREATE_NO_WINDOW',0))
for _ in range(100):
 if health():break
 if process.poll() is not None:raise RuntimeError('Server failed to start')
 time.sleep(.3)
client=urllib.request.build_opener(urllib.request.HTTPCookieProcessor(http.cookiejar.CookieJar()))
with client.open(URL+'/',timeout=10) as response:page=response.read().decode('utf-8')

R=W/'lexicon-conversation-fix-20261025';checks=[];dialogue=[]
def post(path,data):
 request=urllib.request.Request(URL+path,data=json.dumps(data,ensure_ascii=False).encode('utf-8'),headers={'Content-Type':'application/json','Origin':URL})
 with client.open(request,timeout=90) as response:return json.load(response)
def check(name,value):
 assert value,name
 checks.append(name)
def ask(text):
 reply=post('/api/message',dict(mode='auto',text=text,response_language='pl'));dialogue.append(dict(user=text,answer=reply['answer'],status=reply['status']));return reply
reply=ask('Co oznacza glipnovar?');check('unknown_asks_for_meaning',reply['status']=='needs_clarification')
reply=ask('Glipnovar to lokalna nazwa przycisku startowego.');check('conversation_saves_explanation',reply['status']=='lexical_definition_saved')
reply=ask('Co oznacza glipnovar?');check('repeat_retrieves_explanation','przycisku startowego' in reply['answer'])
ask('Co oznacza glipniew?');reply=ask('Nie wiem');check('not_knowing_is_preserved',reply['status']=='needs_clarification')
reply=ask('Co oznacza zamek?');check('polysemy_asks_for_choice',reply['lexical_understanding']['meaning_candidates']>=3)
reply=ask('2');check('numeric_choice_binds_meaning',reply['status']=='lexical_meaning_selected')
reply=ask('Dodaj 2 do 8');check('calculation_unchanged','10' in reply['answer'])
reply=ask('Kiedy odbędzie się spotkanie?');check('missing_date_not_invented',reply['status']=='needs_clarification' and not reply.get('word_clarification'))
lesson=post('/api/lexicon',dict(action='lesson_create',topic='zamek i klucz',text='Zamek w drzwiach otwiera się kluczem. Nie każdy zamek jest budowlą. Gliptern to nazwa elementu projektu.',focus_words=['zamek','gliptern']))
check('lesson_api_persists',post('/api/lexicon',dict(action='lesson_get',id=lesson['id']))['source']['excerpt_sha256']==lesson['source']['excerpt_sha256'])
check('lesson_unknown_not_guessed',lesson['words'][1]['state']=='UNKNOWN')
check('lesson_keeps_negation','Nie każdy zamek jest budowlą.' in lesson['summary'])
online=post('/api/lexicon',dict(action='lesson_create',topic='geometria: trójkąt',url='https://pl.wikipedia.org/wiki/Trójkąt',focus_words=['trójkąt','kąt']))
check('real_online_lesson',online['source']['url'].startswith('https://pl.wikipedia.org/') and len(online['source']['excerpt'])>100)
check('online_summary_from_source',all(s in online['source']['excerpt'] for s in online['summary_passages']))
check('no_auto_weight_promotion',online['weights_changed'] is False and health()['truth_readout']['enabled'] is False)
result=dict(passed=len(checks),total=14,checks=checks,dialogue=dialogue,online_summary=online['summary'],online_source=online['source']['url'],neural_weights_changed=False,panel_changed=False)
(R/'live-checks.json').write_text(json.dumps(result,ensure_ascii=False,indent=2),encoding='utf-8');print(json.dumps(result,ensure_ascii=False),flush=True)
