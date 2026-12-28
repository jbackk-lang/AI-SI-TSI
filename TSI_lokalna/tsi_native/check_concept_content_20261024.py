from pathlib import Path
import importlib.util,json,sys,urllib.request
R=Path((str(__import__('pathlib').Path(__file__).resolve().parents[1] / 'app')));W=Path(__file__).resolve().parent
sys.path.insert(0,str(R));sys.path.insert(0,str(R/'code/manager'))
from concept_reference import lookup
checks=[]
for text,language,word in [('co to jest kat w zadaniu','pl','ramiona'),('Co to jest kąt?','pl','ramiona'),('what is angle in this exercise?','en','rays'),('co to jest odcinek','pl','końcow'),('co to jest trójkąt','pl','trójkąt')]:
 result=lookup(R,text,language);assert result and word in result['answer'].lower(),(text,result);checks.append(text)
spec=importlib.util.spec_from_file_location('current_tutor',R/'application_tutor.py');module=importlib.util.module_from_spec(spec);spec.loader.exec_module(module)
class Tool:
 def run(self,*args):return {'status':'answered','answers':[{'reply':'Kąt jest wyznaczony przez dwa ramiona.'}]}
result=module.respond(Tool(),{'endpoint':'/api/story','request':{}},text='Wyjaśnij zadanie');assert result['answer']=='Kąt jest wyznaczony przez dwa ramiona.';checks.append('answered enum is not explanation')
request=urllib.request.Request('http://127.0.0.1:8795/api/tsi',data=json.dumps({'operation':'text','text':'co to jest kat w zadaniu','language':'pl','engine':'tsi'}).encode(),headers={'Content-Type':'application/json','Origin':'http://127.0.0.1:8795'})
with urllib.request.urlopen(request,timeout=60) as response:result=json.load(response)['response']
assert result['status']=='definition' and 'ramiona' in result['answer'] and result['answer']!='answered';checks.append('actual panel concept answer')
report={'correct':len(checks),'total':len(checks),'checks':checks,'actual_answer':result['answer']}
(W/'course-assistant-20261024/concept-checks.json').write_text(json.dumps(report,ensure_ascii=False,indent=2),encoding='utf-8');print(json.dumps(report,ensure_ascii=True))
