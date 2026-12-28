from pathlib import Path
import json,sys
sys.path.insert(0,(str(__import__('pathlib').Path(__file__).resolve().parents[1] / 'app/code/manager')))
from application_tutor import respond
class Service:
 def __init__(self):self.calls=[]
 def run(self,name,request):
  self.calls.append((name,request));return {'status':'solved','formula':'a*b','given':[{'a':3,'b':4}],'exact':'12','hints':['Zapisz znane długości.','Wybierz pole lub obwód.'],'steps':['Podstaw dane.']}
service=Service();checks=[]
def check(name,value):assert value,name;checks.append(name)
for endpoint,operation in [('/api/academic','academic'),('/api/story','story'),('/api/run','solve'),('/api/foundations','foundations'),('/api/equation-analysis','equation_study'),('/api/quantum-linear','quantum_linear')]:
 result=respond(service,{'endpoint':endpoint,'request':{},'title':operation},intent='explain')
 check('task context '+operation,service.calls[-1][0]==operation and '12' in result['answer'])
ctx={'endpoint':'/api/foundations','request':{'action':'geometry_teacher'},'title':'Prostokąt'}
result=respond(service,ctx,role='teacher',intent='hint');check('teacher hint does not disclose result','12' not in result['answer'])
check('explicit reveal includes result','12' in respond(service,ctx,role='teacher',intent='reveal')['answer'])
check('selected dimension uses current value','7' in respond(service,{'focus':{'label':'Bok a','value':'7','unit':'cm','symbol':'a'}},intent='focus')['answer'])
check('triangle current data','80' in respond(service,{'endpoint':'/api/triangle','request':{'model':'third','values':{'alpha':40,'beta':60}}},intent='reveal')['answer'])
try:respond(service,{'endpoint':'/api/foundations','request':{'action':'lesson_delete'}})
except ValueError:check('context cannot bypass teacher authorization',True)
else:raise AssertionError('protected context')
check('unknown context clarifies',respond(service,{'endpoint':'http://example.org','request':{}})['status']=='needs_clarification')
result={'correct':len(checks),'total':len(checks),'checks':checks}
(Path(__file__).parent/'course-assistant-20261024/checks.json').write_text(json.dumps(result,indent=2),encoding='utf-8');print(json.dumps(result))
