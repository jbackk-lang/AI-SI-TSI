from pathlib import Path
W=Path(__file__).resolve().parent
prefix=(W/'check_live_lexicon_20261025.py').read_text(encoding='utf-8').split('checks=[]',1)[0]
suffix='''
R=W/'lesson-reader-20261025';checks=[];examples=[]
def post(path,data,opener=client):
 request=urllib.request.Request(URL+path,data=json.dumps(data,ensure_ascii=False).encode('utf-8'),headers={'Content-Type':'application/json','Origin':URL})
 with opener.open(request,timeout=90) as response:return json.load(response)
def check(name,value):
 assert value,name
 checks.append(name)
lesson=post('/api/lexicon',dict(action='lesson_create',topic='figury',text='Trójkąt ma trzy boki. Kwadrat ma cztery boki.',focus_words=[]))
for q,expected in [('Ile boków ma trójkąt?','trzy boki.'),('Ile boków ma kwadrat?','cztery boki.')]:
 reply=post('/api/message',dict(mode='auto',text=q,response_language='pl',lesson_id=lesson['id']));examples.append(dict(question=q,answer=reply['answer']))
 check(q,reply['status']=='lesson_answer' and reply['answer']==expected and reply['source_sha256']==lesson['source']['excerpt_sha256'])
reply=post('/api/lexicon',dict(action='lesson_ask',id=lesson['id'],question='Ile waży trójkąt?'));check('missing_property_not_invented',reply['status']=='needs_clarification')
conflict=post('/api/lexicon',dict(action='lesson_create',topic='warianty',text='Trójkąt ma trzy boki. Trójkąt ma cztery boki.',focus_words=[]))
reply=post('/api/message',dict(mode='auto',text='Ile boków ma trójkąt?',response_language='pl',lesson_id=conflict['id']));check('conflict_not_silenced',reply['status']=='needs_clarification' and reply['semantic_state']=='conflict')
other=urllib.request.build_opener(urllib.request.HTTPCookieProcessor(http.cookiejar.CookieJar()))
try:post('/api/lexicon',dict(action='lesson_get',id=lesson['id']),other)
except urllib.error.HTTPError as error:check('other_profile_blocked',error.code==400)
else:raise AssertionError('other_profile_blocked')
reply=post('/api/message',dict(mode='auto',text='Co oznacza glipnovexa?',response_language='pl'));check('word_clarification_preserved',reply['status']=='needs_clarification')
reply=post('/api/message',dict(mode='auto',text='Glipnovexa to nazwa przycisku.',response_language='pl'));check('word_definition_preserved',reply['status']=='lexical_definition_saved')
reply=post('/api/message',dict(mode='auto',text='Dodaj 2 do 8',response_language='pl'));check('arithmetic_preserved',reply['answer']=='10')
reply=post('/api/message',dict(mode='auto',text='Kiedy odbędzie się spotkanie?',response_language='pl'));check('missing_date_preserved',reply['status']=='needs_clarification' and not reply.get('word_clarification'))
check('weight_training_still_off',health()['truth_readout']['enabled'] is False)
result=dict(passed=len(checks),total=10,checks=checks,examples=examples,weights_changed=False,panel_changed=False)
(R/'live-checks.json').write_text(json.dumps(result,ensure_ascii=False,indent=2),encoding='utf-8');print(json.dumps(result,ensure_ascii=False),flush=True)
'''
(W/'check_live_lesson_reader_20261025.py').write_text(prefix+suffix,encoding='utf-8')
