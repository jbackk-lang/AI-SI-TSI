from pathlib import Path
import ast,re,shutil
W=Path(__file__).resolve().parent;S=W/'course-rebuild-20261024';S.mkdir(exist_ok=True);R=Path((str(__import__('pathlib').Path(__file__).resolve().parents[1] / 'app')))
for filename in ('triangle_course.py','teacher_tasks.py','course-workbench.js','course-welcome.html','course-teacher.html'):shutil.copy2(W/filename,S/filename)
js=(S/'course-workbench.js').read_text(encoding='utf-8')
js=js.replace("const destinations=[['/','Warsztat','Workspace']", "const destinations=[['/start','Start','Start'],['/','Warsztat','Workspace']")
js=js.replace("if(location.pathname==='/slownik'||location.pathname==='/lekcje')return;", "if(['/slownik','/lekcje','/start'].includes(location.pathname))return;")
js=js.replace("const level=levels(box),text=create('div',null,box);", "const level=levels(box),text=create('div',null,box);level.value='secondary';create('p',T('Wartość i jednostka tworzą informację o wielkości fizycznej. Masa to kg, siła to N; pole i objętość mają inne potęgi jednostek.','A quantity needs a value and a unit. Mass uses kg, force uses N; area and volume use different unit powers.'),box);")
welcome='''
function welcome(){
 if(!['/start','/'].includes(location.pathname))return;
 let box=document.getElementById('course-welcome');if(!box){box=create('section',null);box.id='course-welcome';main.querySelector('.tsi-page-links')?.after(box);}if(!box.isConnected)main.prepend(box);
 box.className='course-work';box.dataset.noTranslate='true';box.replaceChildren();
 create('h1',T('Witaj w TSI — wybierz swoją drogę','Welcome to TSI — choose your path'),box);
 create('p',T('1. Wybierz dział. 2. Ustaw poziom. 3. Przełącz Obliczenia, Wiadomości albo Naukę z TSI.','1. Choose a subject. 2. Select a level. 3. Switch between Calculations, Knowledge and Learn with TSI.'),box);
 const studyLevel=levels(box);studyLevel.value='basic';
 const table=create('table',null,box),head=create('tr',null,table);for(const label of [T('Gdzie','Where'),T('Co znajdziesz','What you will find')])create('th',label,head);
 const rows=[['/#tsi-task-menu','Równania i wykresy','Equations and graphs','Rozwiązania, własności funkcji i sprawdzanie przekształceń.','Solutions, function properties and step checks.'],['/zadania-tekstowe','Zadania tekstowe','Word problems','Dane, niewiadome, jednostki i zależności; także lekcje kątów.','Givens, unknowns, units and relations; also angle lessons.'],['/geometria','Figury, bryły i kąty','Figures, solids and angles','Od boków i kątów do pól, powierzchni i objętości.','From sides and angles to areas, surfaces and volumes.'],['/fizyka','Fizyka','Physics','Podstawy wielkości i jednostek, modele prętów oraz własne próby.','Quantities and units, member models and student attempts.'],['/akademickie','Akademickie','Academic','Całki, macierze, logika oraz audyt rozumowania.','Integrals, matrices, logic and reasoning audit.'],['/slownik','Słownik','Glossary','Pojęcia i przykłady.','Concepts and examples.'],['/nauczyciel','Panel nauczyciela','Teacher panel','Dodawanie i wycofywanie zadań według działu oraz poziomu; chronione hasłem.','Add and withdraw exercises by subject and level; password protected.']];
 for(const[url,pl,english,description,englishDescription]of rows){const row=create('tr',null,table),cell=create('td',null,row),link=create('a',T(pl,english),cell);link.href=url;row.dataset.target=url;create('td',T(description,englishDescription),row);}
 function filterLevel(){for(const row of table.querySelectorAll('tr[data-target]'))row.hidden=(row.dataset.target==='/fizyka'&&studyLevel.value==='basic')||(row.dataset.target==='/akademickie'&&studyLevel.value!=='university');}studyLevel.onchange=filterLevel;filterLevel();
 create('p',T('Poziomy: podstawowy — rysunek i proste kroki; licealny — twierdzenia i wzory; akademicki — wektory i założenia. Jeśli brakuje danych, TSI powinno o nie zapytać.','Levels: basic — diagrams and small steps; secondary — theorems and formulas; university — vectors and assumptions. TSI should ask when data are missing.'),box);
}
'''
js=js.replace("let previousLanguage=document.documentElement.lang;function render(){navigation();",welcome+"\nlet previousLanguage=document.documentElement.lang;function render(){navigation();welcome();")
js=js.replace("const en=()=>", "if(['/start','/nauczyciel'].includes(location.pathname)){try{document.documentElement.lang=localStorage.getItem('tsi.ui.language')||'pl';}catch{}}\nconst en=()=>",1)
js=js.replace("navigation();let tries=0;", "if(['/start','/nauczyciel'].includes(location.pathname)){const label=create('label','PL / EN',main),language=create('select',null,label);for(const code of ['pl','en']){const op=create('option',code.toUpperCase(),language);op.value=code;}language.value=document.documentElement.lang;language.onchange=()=>{document.documentElement.lang=language.value;try{localStorage.setItem('tsi.ui.language',language.value);}catch{}};}\nnavigation();let tries=0;",1)
js=js.replace("triangle.addEventListener('tsi:load-triangle'", "function matchShape(){const shape=document.getElementById('geo-shape');triangle.hidden=!!shape&&!['triangle','right_triangle'].includes(shape.value);}document.getElementById('geo-shape')?.addEventListener('change',matchShape);matchShape();\n triangle.addEventListener('tsi:load-triangle'",1)
js=js.replace("const params=event.detail;level.value=", "const params=event.detail;const shape=document.getElementById('geo-shape');if(shape){shape.value='triangle';shape.dispatchEvent(new Event('change',{bubbles:true}));}level.value=",1)
js=js.replace("link.href='#triangle-course';", "link.href='#triangle-course';link.onclick=()=>{const shape=document.getElementById('geo-shape');if(shape){shape.value='triangle';shape.dispatchEvent(new Event('change',{bubbles:true}));}};",1)
(S/'course-workbench.js').write_text(js,encoding='utf-8')
server=(R/'dashboard_server.py').read_text(encoding='utf-8')
anchor='class Handler(BaseHTTPRequestHandler):'
server=server.replace(anchor,"from teacher_tasks import TeacherTasks\nCOURSE_TASKS=TeacherTasks(ROOT/'runtime/teacher_tasks.sqlite')\n\n"+anchor,1)
anchor="  if self.path=='/api/tsi/status':"
insert="""  if self.path.startswith('/api/teacher-tasks'):
   from urllib.parse import urlsplit,parse_qs
   parsed=urlsplit(self.path)
   if parsed.path!='/api/teacher-tasks':self.respond(404,dict(error='Nie znaleziono.'));return
   query=parse_qs(parsed.query);topic=query.get('topic',[None])[0]
   try:self.respond(200,COURSE_TASKS.list(topic,admin=ADMIN_AUTH.authenticated(self.headers.get('Cookie'))))
   except ValueError as error:self.respond(400,dict(error=str(error)))
   return
  if self.path=='/nauczyciel' and not ADMIN_AUTH.authenticated(self.headers.get('Cookie')):
   page=login_page(ADMIN_AUTH.configured()).decode('utf-8').replace('/lekcje','/nauczyciel').replace('panelu poprawek','panelu nauczyciela').replace('panel poprawek','panel nauczyciela')
   self.respond(200,page.encode('utf-8'),'text/html; charset=utf-8');return
"""
assert anchor in server;server=server.replace(anchor,insert+anchor,1)
anchor="  files['/coordinate-visuals.js']="
insert="""  files['/start']=('dashboard/course-welcome.html','text/html; charset=utf-8')
  files['/nauczyciel']=('dashboard/course-teacher.html','text/html; charset=utf-8')
  files['/course-workbench.js']=('dashboard/course-workbench.js','text/javascript; charset=utf-8')
"""
server=server.replace(anchor,insert+anchor,1)
server=server.replace("if self.path not in ('/api/tsi',", "if self.path not in ('/api/triangle','/api/teacher-tasks','/api/teacher-check','/api/tsi',",1)
server=server.replace("else 16384):", "else 65536 if self.path in ('/api/teacher-tasks','/api/teacher-check') else 16384):",1)
anchor="   if self.path=='/api/tsi':"
insert="""   if self.path in ('/api/triangle','/api/teacher-tasks','/api/teacher-check'):
    if origin!=expected or self.headers.get('Host')!='127.0.0.1:'+str(self.server.server_port):self.respond(403,dict(error='Niedozwolone pochodzenie żądania.'));return
    if self.path=='/api/teacher-tasks':
     if not ADMIN_AUTH.authenticated(self.headers.get('Cookie')):self.respond(401,dict(error='Zaloguj się do panelu nauczyciela.',login='/nauczyciel'));return
     result=COURSE_TASKS.edit(data)
    elif self.path=='/api/teacher-check':result=COURSE_TASKS.check(data)
    else:
     from triangle_course import run as triangle_lesson
     result=triangle_lesson(data)
    self.respond(200,result);return
"""
assert anchor in server;server=server.replace(anchor,insert+anchor,1);ast.parse(server);(S/'dashboard_server.py').write_text(server,encoding='utf-8')
gateway=(R/'application_tsi_gateway.py').read_text(encoding='utf-8')
anchor="    from application_dialogue_client import ApplicationDialogue"
insert="""    if operation=='text':
     from triangle_course import read_text
     lesson=read_text(request['text'],request.get('language','pl'))
     if lesson is not None:return {'schema':'tsi.application/1','application':self.application,'operation':'text','response':lesson,'connection':self.status()}
"""
assert anchor in gateway;gateway=gateway.replace(anchor,insert+anchor,1);ast.parse(gateway);(S/'application_tsi_gateway.py').write_text(gateway,encoding='utf-8')
dashboard=S/'dashboard';dashboard.mkdir(exist_ok=True)
for page in (R/'dashboard').glob('*.html'):
 text=page.read_text(encoding='utf-8')
 text=text.replace("if(request.action==='geometry_teacher'&&", "if(['geometry_teacher','physics'].includes(request.action)&&")
 text=text.replace("let state=null,wrong='',scope='answer';", "let state=null,wrong='',scope='answer';\n if(typeof result.student?.correct==='boolean'&&((request.action==='check'&&result.assessment_scope==='angle_answer')||request.id&&request.answer)){state=result.student.correct?'correct':'incorrect';if(state==='incorrect')wrong=String(request.student_answer||request.answer);scope='angle_answer';return {state,scope,wrong,reason:result.answer||'',category:scope};}")
 text=text.replace("['/api/academic','/api/foundations'].includes", "['/api/academic','/api/foundations','/api/triangle','/api/teacher-check'].includes")
 text+='\n<script src="/course-workbench.js"></script>\n'
 (dashboard/page.name).write_text(text,encoding='utf-8')
print('Przygotowano nowe lekcje, wspólny układ, start, panel nauczyciela i przepływ rozmowy.')
