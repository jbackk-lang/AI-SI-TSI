from pathlib import Path
import ast,shutil
W=Path(__file__).resolve().parent;S=W/'course-assistant-20261024';S.mkdir(exist_ok=True);R=Path((str(__import__('pathlib').Path(__file__).resolve().parents[1] / 'app')))
for name in ('application_tutor.py','virtual_assistant.js'):shutil.copy2(W/name,S/name)
server=(R/'dashboard_server.py').read_text(encoding='utf-8')
server=server.replace("  files['/course-workbench.js']=", "  files['/virtual-assistant.js']=('dashboard/virtual_assistant.js','text/javascript; charset=utf-8')\n  files['/course-workbench.js']=",1)
server=server.replace("if self.path in ('/api/teacher-tasks','/api/teacher-check')", "if self.path in ('/api/teacher-tasks','/api/teacher-check','/api/tsi')",1)
ast.parse(server);(S/'dashboard_server.py').write_text(server,encoding='utf-8')
gateway=(R/'application_tsi_gateway.py').read_text(encoding='utf-8')
old="""     from triangle_course import read_text
     lesson=read_text(request['text'],request.get('language','pl'))
     if lesson is not None:return {'schema':'tsi.application/1','application':self.application,'operation':'text','response':lesson,'connection':self.status()}
"""
new="""     from triangle_course import read_text
     import re,time
     text=request['text'];language=request.get('language','pl')
     if not hasattr(self,'triangle_turns'):self.triangle_turns={}
     previous=self.triangle_turns.get(memory_profile)
     follow=re.fullmatch(r'\\s*[0-9]{1,5}(?:[.,][0-9]{1,6}|/[0-9]{1,5})?\\s*°?\\s*(?:i|oraz|and|;|,)\\s*[0-9]{1,5}(?:[.,][0-9]{1,6}|/[0-9]{1,5})?\\s*°?[.!]?\\s*',text)
     probe=previous[1]+' '+text if previous and time.monotonic()-previous[0]<1800 and follow else text
     lesson=read_text(probe,language)
     active=request.get('task_context');intent=request.get('tutor_intent')
     if active and (intent or lesson is None or lesson.get('status')=='needs_clarification'):
      from application_tutor import respond
      result=respond(self.math_service,active,text,request.get('assistant_role','helper'),intent,language,request.get('hint_index',0),self.root)
      return {'schema':'tsi.application/1','application':self.application,'operation':'text','response':result,'connection':self.status()}
     if lesson is not None:
      if lesson.get('status')=='needs_clarification':
       if len(self.triangle_turns)>128:self.triangle_turns.pop(next(iter(self.triangle_turns)))
       self.triangle_turns[memory_profile]=(time.monotonic(),probe)
      else:self.triangle_turns.pop(memory_profile,None)
      return {'schema':'tsi.application/1','application':self.application,'operation':'text','response':lesson,'connection':self.status()}
     self.triangle_turns.pop(memory_profile,None)
    if operation=='new_conversation' and hasattr(self,'triangle_turns'):self.triangle_turns.pop(memory_profile,None)
"""
assert old in gateway;gateway=gateway.replace(old,new,1);ast.parse(gateway);(S/'application_tsi_gateway.py').write_text(gateway,encoding='utf-8')
js=(R/'dashboard/course-workbench.js').read_text(encoding='utf-8')
js=js.replace(",['/lekcje','Poprawki TSI','TSI corrections']",'')
js=js.replace("function show(row){exercise.replaceChildren();", "function show(row){window.dispatchEvent(new CustomEvent('tsi:lesson-context',{detail:{schema:'tsi.lesson_context/1',endpoint:'/api/teacher-task',request:{id:row.id},title:row.title}}));exercise.replaceChildren();")
js=js.replace("create('p',row.prompt,exercise);", "create('p',row.prompt,exercise).dataset.lessonPrompt='true';",1)
js=js.replace("fields[key].oninput=clear;", "fields[key].dataset.courseSymbol=key;fields[key].oninput=clear;",1)
console='''
function teacherConsole(){
 if(location.pathname!=='/nauczyciel')return;
 document.getElementById('teacher-console-controls')?.remove();document.getElementById('teacher-tsi-learning')?.remove();
 const controls=create('section',null);controls.id='teacher-console-controls';controls.className='course-work';bank.before(controls);create('h1',T('Panel nauczyciela','Teacher control panel'),controls);
 create('p',T('Jedno logowanie: zadania uczniów oraz poprawki i uczenie TSI.','One sign-in: student exercises and TSI corrections and training.'),controls);
 const tasks=create('button',T('Zadania dla uczniów','Student exercises'),controls),training=create('button',T('Poprawki i uczenie TSI','TSI corrections and training'),controls),logout=create('button',T('Wyloguj','Sign out'),controls);
 const box=create('section',null,main);box.id='teacher-tsi-learning';box.hidden=true;box.className='course-work';let frame=null;
 tasks.onclick=()=>{bank.hidden=false;box.hidden=true;tasks.setAttribute('aria-pressed','true');training.setAttribute('aria-pressed','false');};
 training.onclick=()=>{bank.hidden=true;box.hidden=false;training.setAttribute('aria-pressed','true');tasks.setAttribute('aria-pressed','false');if(!frame){frame=create('iframe',null,box);frame.src='/lekcje';frame.title=T('Poprawki i uczenie TSI — panel chroniony','TSI corrections and training — protected panel');frame.style.cssText='width:100%;height:1000px;border:0;background:white';}};
 logout.onclick=async()=>{try{await api('/api/admin/logout',{});location.href='/nauczyciel';}catch(error){create('p',error.message,controls);}};tasks.click();
}
'''
js=js.replace("let previousLanguage=document.documentElement.lang;function render()",console+"\nlet previousLanguage=document.documentElement.lang;function render()",1)
js=js.replace('physicsBasics();taskBank();','physicsBasics();taskBank().then(teacherConsole);',1)
js+='\n(()=>{if(!document.querySelector(\'script[src="/virtual-assistant.js"]\')){const script=document.createElement("script");script.src="/virtual-assistant.js";document.body.append(script);}})();\n'
(S/'course-workbench.js').write_text(js,encoding='utf-8')
print('Przygotowano wspólnego wirtualnego asystenta, kontekst wymiarów i chronioną konsolę nauczyciela.')
