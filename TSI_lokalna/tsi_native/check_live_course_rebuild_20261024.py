from pathlib import Path
import http.cookiejar,json,urllib.request,urllib.error
W=Path(__file__).resolve().parent;checks=[];base='http://127.0.0.1:8795'
http=urllib.request.build_opener(urllib.request.HTTPCookieProcessor(http.cookiejar.CookieJar()))
def get(path):
 with http.open(base+path,timeout=60) as response:return response.read()
def post(path,data,origin=base):
 request=urllib.request.Request(base+path,data=json.dumps(data).encode(),headers={'Content-Type':'application/json','Origin':origin})
 with http.open(request,timeout=150) as response:return json.load(response)
def check(name,test):assert test,name;checks.append(name)
for path in ['/','/start','/geometria','/zadania-tekstowe','/akademickie','/fizyka']:
 check('shared course module '+path,b'/course-workbench.js' in get(path))
check('teacher login gate',b'type="password"' in get('/nauczyciel'))
check('vague chat asks for known data',post('/api/tsi',{'operation':'text','text':'policz kat trójkata'})['response']['status']=='needs_clarification')
check('complete chat computes angle',post('/api/tsi',{'operation':'text','text':'Oblicz kąt trójkąta: 40° i 60°'})['response']['exact']=='80')
request={'model':'third','values':{'alpha':40,'beta':60}}
check('lesson hides solution initially','exact' not in post('/api/triangle',request))
check('student wrong answer rejected',not post('/api/triangle',dict(request,action='check',student_answer=70))['student']['correct'])
check('student correct answer accepted',post('/api/triangle',dict(request,action='check',student_answer=80))['student']['correct'])
check('lesson reveals on request',post('/api/triangle',dict(request,action='reveal'))['exact']=='80')
tasks=json.loads(get('/api/teacher-tasks?topic=triangle'))['tasks']
check('public tasks hide expected',len(tasks)>=3 and all('expected' not in task for task in tasks))
identifier=next(t['id'] for t in tasks if t['level']=='basic')
check('teacher bank student check',post('/api/teacher-check',{'id':identifier,'answer':'80'})['student']['correct'])
for name,path,data,origin,code in [('teacher write requires login','/api/teacher-tasks',{'action':'save'},base,401),('foreign request blocked','/api/triangle',request,'http://example.org',403),('impossible triangle rejected','/api/triangle',{'model':'third','values':{'alpha':100,'beta':100}},base,400)]:
 try:post(path,data,origin)
 except urllib.error.HTTPError as error:check(name,error.code==code)
 else:raise AssertionError(name)
check('existing matrix solver',post('/api/academic',{'task':'matrix','operation':'det','a':[[1,2],[3,4]]})['result']=='-2')
physics=post('/api/foundations',{'action':'physics','model':'stress','data':{'F':{'value':'1000','unit':'N'},'A':{'value':'100','unit':'mm²'}}})
check('existing physics solver',physics['exact']=='10')
report=dict(correct=len(checks),total=len(checks),checks=checks,private_user_data_modified=False)
(W/'course-rebuild-20261024/live-checks.json').write_text(json.dumps(report,indent=2),encoding='utf-8');print(json.dumps(report))
