from pathlib import Path
import ast,shutil
W=Path(__file__).resolve().parent;S=W/'ai-login-20261024';S.mkdir(exist_ok=True);R=Path((str(__import__('pathlib').Path(__file__).resolve().parents[1] / 'app')))
for name in ('ai_access.py','protected_login.py','ai_settings.js','protected_panel_locale.js'):shutil.copy2(W/name,S/name)
server=(R/'dashboard_server.py').read_text(encoding='utf-8')
server=server.replace('from teacher_tasks import TeacherTasks','from ai_access import AIAccess\nAI_ACCESS=AIAccess(ROOT/\'runtime/ai-access.json\')\nfrom protected_login import login_page as protected_login\nfrom teacher_tasks import TeacherTasks',1)
anchor="  if self.path.startswith('/api/teacher-tasks'):"
server=server.replace(anchor,"  if self.path=='/api/ai/status':self.respond(200,AI_ACCESS.status());return\n"+anchor,1)
start=server.index("  if self.path=='/nauczyciel' and not ADMIN_AUTH.authenticated")
end=server.index("  files={'/'",start)
server=server[:start]+"""  if self.path in ('/nauczyciel','/lekcje') and not ADMIN_AUTH.authenticated(self.headers.get('Cookie')):
   self.respond(200,protected_login(ADMIN_AUTH.configured(),self.path),'text/html; charset=utf-8');return
"""+server[end:]
server=server.replace("  files['/virtual-assistant.js']=('dashboard/virtual-assistant.js'", "  files['/virtual-assistant.js']=('dashboard/virtual_assistant.js'")
anchor="  files['/virtual-assistant.js']="
server=server.replace(anchor,"  files['/ai-settings.js']=('dashboard/ai_settings.js','text/javascript; charset=utf-8')\n  files['/protected-panel-locale.js']=('dashboard/protected_panel_locale.js','text/javascript; charset=utf-8')\n"+anchor,1)
server=server.replace("if self.path not in ('/api/triangle',", "if self.path not in ('/api/ai/config','/api/ai/test','/api/triangle',",1)
anchor="   if self.path in ('/api/triangle','/api/teacher-tasks','/api/teacher-check'):"
insert="""   if self.path in ('/api/ai/config','/api/ai/test'):
    if origin!=expected or self.headers.get('Host')!='127.0.0.1:'+str(self.server.server_port):self.respond(403,dict(error='Niedozwolone pochodzenie żądania.'));return
    if not ADMIN_AUTH.authenticated(self.headers.get('Cookie')):self.respond(401,dict(error='Zaloguj się do panelu nauczyciela.',login='/nauczyciel'));return
    self.respond(200,AI_ACCESS.save(data) if self.path=='/api/ai/config' else AI_ACCESS.models());return
"""
server=server.replace(anchor,insert+anchor,1)
old="    self.respond(200,TSI_APPLICATION.run(data,memory_profile=application_memory_profile(self)));return"
new="""    profile=application_memory_profile(self)
    if data.get('operation')=='new_conversation':AI_ACCESS.clear(profile)
    if data.get('engine','tsi')=='openai' and data.get('operation','text')=='text':
     self.respond(200,{'schema':'tsi.application/1','application':'math-validator','operation':'text','response':AI_ACCESS.generate(data,profile)});return
    if data.get('engine','tsi') not in ('tsi','openai'):raise ValueError('Nieznany silnik / Unknown engine.')
    self.respond(200,TSI_APPLICATION.run(data,memory_profile=profile));return"""
assert old in server;server=server.replace(old,new,1);ast.parse(server);(S/'dashboard_server.py').write_text(server,encoding='utf-8')
js=(R/'dashboard/course-workbench.js').read_text(encoding='utf-8')
js+='''
(()=>{for(const url of ['/ai-settings.js','/protected-panel-locale.js']){if(!document.querySelector('script[src="'+url+'"]')){const script=document.createElement('script');script.src=url;document.body.append(script);}}})();
'''
js=js.replace("const fresh=create('button',T('Nowe zadanie','New exercise'),form);", "const back=create('a',T('Powrót do zadań','Return to exercises'),form);back.href='/start';back.style.cssText='display:inline-block;font:inherit;padding:10px;border:1px solid #acc6be;border-radius:7px;background:#2368a2;color:white;text-decoration:none;margin:6px 8px 6px 0';const fresh=create('button',T('Nowe zadanie','New exercise'),form);",1)
(S/'course-workbench.js').write_text(js,encoding='utf-8')
virtual=(R/'dashboard/virtual_assistant.js').read_text(encoding='utf-8').replace("message('TSI',result.answer||JSON.stringify(result));", "message(result.engine==='openai'?'AI · '+result.model:'TSI',result.answer||JSON.stringify(result));")
(S/'virtual_assistant.js').write_text(virtual,encoding='utf-8')
print('Przygotowano rzeczywisty wybór silnika, chronione ustawienia API, instrukcję i pełne logowanie PL/EN.')
