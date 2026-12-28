from pathlib import Path
import io,json,tempfile,urllib.error
from ai_access import AIAccess,protect
from protected_login import login_page
checks=[]
def check(name,value):assert value,name;checks.append(name)
key='test_only_key_1234567890'
encrypted=protect(key);check('Windows encryption round trip',protect(encrypted,decode=True)==key)
check('encrypted value is not plaintext',key not in encrypted)
calls=[]
def fake(request,timeout):
 calls.append(request)
 if request.full_url.endswith('/models'):return io.BytesIO(json.dumps({'data':[{'id':'test-model'}]}).encode())
 return io.BytesIO(json.dumps({'output':[{'type':'reasoning'},{'type':'message','content':[{'type':'output_text','text':'Test answer.'}]}],'usage':{'input_tokens':10,'output_tokens':3}}).encode())
W=Path(__file__).resolve().parent
with tempfile.TemporaryDirectory(dir=W,prefix='ai-check-') as temporary:
 access=AIAccess(Path(temporary)/'access.json',opener=fake)
 check('no credentials by default',not access.status()['configured'])
 try:access.generate({'text':'Hello'})
 except ValueError:check('AI cannot run without key',True)
 access.save({'api_key':key,'model':'','enabled':False})
 check('save key before choosing model',access.status()['has_key'] and not access.status()['configured'])
 check('available model parsing',access.models()['models']==['test-model'])
 access.save({'api_key':'','model':'test-model','enabled':False})
 try:access.generate({'text':'Hello'})
 except ValueError:check('teacher enable required',True)
 access.save({'api_key':'','model':'test-model','enabled':True})
 result=access.generate({'text':'Explain the exercise','assistant_role':'teacher','task_context':{'title':'Triangle'}},'test-profile')
 check('parse message after reasoning item',result['answer']=='Test answer.')
 payload=json.loads(calls[-1].data)
 check('response storage explicitly disabled',payload['store'] is False)
 check('current task sent as user data','Triangle' in payload['input'][-1]['content'])
 check('credentials excluded from payload',key not in json.dumps(payload))
 check('credentials excluded from status',key not in json.dumps(access.status()))
 check('credentials encrypted on disk',key not in access.path.read_text())
 access.generate({'text':'Why?'},'test-profile');check('AI conversation continuity',len(json.loads(calls[-1].data)['input'])==3)
 access.clear('test-profile');access.generate({'text':'Hello'},'test-profile');check('new conversation clears AI history',len(json.loads(calls[-1].data)['input'])==1)
 def offline(*args,**kwargs):raise urllib.error.URLError('offline')
 access.opener=offline
 try:access.generate({'text':'Hello'})
 except ValueError as error:check('offline message offers local TSI','TSI' in str(error))
 for configured in (False,True):
  html=login_page(configured).decode();check('PL EN login '+str(configured),'Return to exercises' in html and 'Powrót do zadań' in html and 'class="action"' in html)
report={'correct':len(checks),'total':len(checks),'checks':checks,'network_calls':'mock only; no real provider request or real API key used'}
(W/'ai-login-20261024/checks.json').write_text(json.dumps(report,indent=2),encoding='utf-8');print(json.dumps(report))
