from pathlib import Path
import json,urllib.request,urllib.error
W=Path(__file__).resolve().parent;base='http://127.0.0.1:8795';checks=[]
def get(path):
 with urllib.request.urlopen(base+path,timeout=60) as response:return response.read()
def post(path,data,origin=base):
 request=urllib.request.Request(base+path,data=json.dumps(data).encode(),headers={'Content-Type':'application/json','Origin':origin})
 with urllib.request.urlopen(request,timeout=60) as response:return json.load(response)
def check(name,value):assert value,name;checks.append(name)
state=json.loads(get('/api/ai/status'));check('public status excludes key','key' not in state and state['key_disclosed'] is False)
for path in ['/ai-settings.js','/protected-panel-locale.js','/virtual-assistant.js']:check('asset '+path,len(get(path))>100)
for path in ['/nauczyciel','/lekcje']:
 html=get(path).decode();check('bilingual password page '+path,'Return to exercises' in html and 'Powrót do zadań' in html and 'class="action"' in html)
for name,path,data,origin,expected in [('AI settings require login','/api/ai/config',{},base,401),('API connection test requires login','/api/ai/test',{},base,401),('AI settings reject foreign origin','/api/ai/config',{},'http://example.org',403),('TSI training remains protected','/api/foundations',{'action':'learning_status'},base,401)]:
 try:post(path,data,origin)
 except urllib.error.HTTPError as error:check(name,error.code==expected)
 else:raise AssertionError(name)
if not state['configured']:
 try:post('/api/tsi',{'operation':'text','text':'Test','engine':'openai'})
 except urllib.error.HTTPError as error:check('AI without key gives configuration message',error.code==400 and 'AI' in json.load(error)['error'])
 else:raise AssertionError('unconfigured AI')
result=post('/api/tsi',{'operation':'text','text':'Oblicz kąt trójkąta: 40° i 60°','engine':'tsi'})
check('local TSI works without AI',result['response']['exact']=='80')
report={'correct':len(checks),'total':len(checks),'checks':checks,'real_paid_provider_requests':0,'real_api_key_read_or_used':False}
(W/'ai-login-20261024/live-checks.json').write_text(json.dumps(report,indent=2),encoding='utf-8');print(json.dumps(report))
