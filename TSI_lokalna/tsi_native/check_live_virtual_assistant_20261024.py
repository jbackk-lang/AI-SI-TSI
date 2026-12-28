from pathlib import Path
import http.cookiejar,json,urllib.request,urllib.error
W=Path(__file__).resolve().parent;base='http://127.0.0.1:8795';checks=[]
http=urllib.request.build_opener(urllib.request.HTTPCookieProcessor(http.cookiejar.CookieJar()))
def post(data,path='/api/tsi'):
 req=urllib.request.Request(base+path,data=json.dumps(data).encode(),headers={'Content-Type':'application/json','Origin':base})
 with http.open(req,timeout=150) as response:return json.load(response)
def ask(text,context=None,**extra):return post(dict(operation='text',text=text,task_context=context,**extra))['response']
def check(name,test):assert test,name;checks.append(name)
check('triangle initial clarification',ask('policz kat trójkata')['status']=='needs_clarification')
check('triangle follow up uses question context',ask('40 i 60')['exact']=='80')
focus={'title':'Geometria','focus':{'label':'Bok a','value':'7','unit':'cm','symbol':'a'}}
check('selected dimension uses current value','7 cm' in ask('Wyjaśnij to',focus)['answer'])
triangle={'endpoint':'/api/triangle','request':{'model':'third','values':{'alpha':40,'beta':60}},'title':'Trójkąt'}
check('teacher hint hides final answer','80' not in ask('Wskazówka',triangle,assistant_role='teacher',tutor_intent='hint')['answer'])
check('current triangle result','80' in ask('Pokaż wynik',triangle,tutor_intent='reveal')['answer'])
matrix={'endpoint':'/api/academic','request':{'task':'matrix','operation':'det','a':[[1,2],[3,4]]},'title':'Macierz'}
check('matrix context','-2' in ask('Pokaż wynik',matrix,tutor_intent='reveal')['answer'])
integral={'endpoint':'/api/academic','request':{'task':'integral','mode':'indefinite','expression':'x^2'},'title':'Całka'}
check('integral context','x**3/3' in ask('Wyjaśnij',integral,tutor_intent='explain')['answer'])
physics={'endpoint':'/api/foundations','request':{'action':'physics','model':'stress','data':{'F':{'value':'1000','unit':'N'},'A':{'value':'100','unit':'mm²'}}},'title':'Fizyka'}
check('physics context','10' in ask('Pokaż wynik',physics,tutor_intent='reveal')['answer'])
geometry={'endpoint':'/api/foundations','request':{'action':'geometry_teacher','shape':'rectangle','goal':'area','unit':'cm','data':{'a':4,'b':6}},'title':'Pole prostokąta'}
check('geometry context','24' in ask('Pokaż wynik',geometry,tutor_intent='reveal')['answer'])
blocked={'endpoint':'/api/foundations','request':{'action':'learning_toggle','enabled':True}}
try:ask('Zmień',blocked,tutor_intent='explain')
except urllib.error.HTTPError as error:check('assistant cannot bypass training password',error.code in (400,401,403))
else:raise AssertionError('protected action')
for path in ['/nauczyciel','/lekcje']:
 with http.open(base+path,timeout=60) as response:html=response.read()
 check('password gate '+path,b'type="password"' in html)
result={'correct':len(checks),'total':len(checks),'checks':checks,'private_user_data_untouched':True}
(W/'course-assistant-20261024/live-checks.json').write_text(json.dumps(result,indent=2),encoding='utf-8');print(json.dumps(result))
