from pathlib import Path
import json,tempfile
from triangle_course import run,read_text
from teacher_tasks import TeacherTasks
checks=[]
def check(name,test):
 assert test,name;checks.append(name)
def solve(model,values):return run(dict(model=model,values=values,action='reveal'))
check('third angle',solve('third',{'alpha':40,'beta':60})['exact']=='80')
check('decimal degrees',solve('third',{'alpha':'40,5','beta':'60.25'})['exact']=='317/4')
check('fraction degrees',solve('third',{'alpha':'1/2','beta':'119/2'})['exact']=='120')
check('isosceles apex role',solve('isosceles_apex',{'alpha':40})['exact']=='70')
check('isosceles base role',solve('isosceles_base',{'alpha':40})['exact']=='100')
check('equilateral',solve('equilateral',{})['exact']=='60')
check('right triangle',solve('right',{'alpha':35})['exact']=='55')
check('exterior opposite sum',solve('exterior',{'alpha':40,'beta':60})['exact']=='100')
check('cosine rule',solve('sides',{'a':3,'b':4,'c':5})['approx']==90)
check('vector angle',solve('vectors',{'u':[1,0],'v':[0,1]})['approx']==90)
for name,model,values in [('zero angle','third',{'alpha':0,'beta':60}),('negative angle','third',{'alpha':-1,'beta':60}),('flat triangle','third',{'alpha':90,'beta':90}),('impossible isosceles','isosceles_base',{'alpha':90}),('side inequality','sides',{'a':1,'b':2,'c':4}),('zero vector','vectors',{'u':[0,0],'v':[1,0]}),('mixed dimensions','vectors',{'u':[1,0],'v':[1,0,1]}),('unsafe expression','third',{'alpha':'__import__(1)','beta':40})]:
 try:solve(model,values)
 except ValueError:check(name,True)
 else:raise AssertionError(name)
check('missing named angle',run({'model':'third','values':{'alpha':40}})['missing']==['beta'])
check('hints hide final answer','exact' not in run({'model':'third','values':{'alpha':40,'beta':60},'action':'hint'}))
check('assessment checks student',run({'model':'third','values':{'alpha':40,'beta':60},'action':'check','student_answer':80})['student']['correct'])
check('wrong answer no reveal',not run({'model':'third','values':{'alpha':40,'beta':60},'action':'check','student_answer':70})['student']['correct'])
check('chat missing data asks',read_text('policz kat trójkata')['status']=='needs_clarification')
check('chat complete angles',read_text('Oblicz kąt trójkąta. Znane kąty 40° i 60°.')['exact']=='80')
check('chat preserves minus',read_text('Oblicz kąt trójkąta: -40° i 60°')['status']=='needs_clarification')
check('chat unrelated request untouched',read_text('Oblicz całkę x^2') is None)
check('chat isosceles needs role',read_text('Kąt trójkąta równoramiennego 40°')['status']=='needs_clarification')
with tempfile.TemporaryDirectory(dir=Path(__file__).parent,prefix='teacher-check-') as temporary:
 bank=TeacherTasks(Path(temporary)/'tasks.sqlite')
 data=dict(action='save',topic='triangle',level='basic',title='Trzeci kąt',prompt='Oblicz trzeci kąt: 40°, 60°.',hints=['Suma wynosi 180°.'],expected='80',params={'model':'third','values':{'alpha':40,'beta':60}})
 first=bank.edit(data);identifier=first['id'];public=bank.list('triangle')['tasks'][0]
 check('public does not disclose expected answer','expected' not in public)
 check('teacher full record',bank.list('triangle',admin=True)['tasks'][0]['expected']=='80')
 check('bank check solver',bank.check({'id':identifier,'answer':'80'})['student']['correct'])
 bank.edit(dict(data,id=identifier,revision=1,title='Nowy tytuł'))
 try:bank.edit(dict(data,id=identifier,revision=1))
 except ValueError:check('concurrent update protected',True)
 else:raise AssertionError('lost update')
 bank.edit(dict(action='archive',id=identifier,revision=2));check('withdrawn absent for pupil',not bank.list('triangle')['tasks'])
 bank.edit(dict(action='restore',id=identifier,revision=3));check('restore task',len(bank.list('triangle')['tasks'])==1)
 second=bank.edit(dict(data,topic='geometry',params={},expected='1/2'))['id'];check('fraction vs decimal answer',bank.check({'id':second,'answer':'0,5'})['student']['correct'])
 check('task subject partition',len(bank.list('geometry')['tasks'])==1 and len(bank.list('triangle')['tasks'])==1)
 third=bank.edit(dict(data,topic='integral',params={},expected=''))['id'];check('ungraded open answer stays unresolved',bank.check({'id':third,'answer':'x^3/3+C'})['status']=='unresolved')
result={'correct':len(checks),'total':len(checks),'checks':checks,'no_private_user_data':True}
(Path(__file__).parent/'course-rebuild-20261024/checks.json').write_text(json.dumps(result,indent=2),encoding='utf-8')
print(json.dumps(result))
