from pathlib import Path
W=Path(__file__).resolve().parent
text=(W/'deploy_course_rebuild_20261024.py').read_text(encoding='utf-8')
for old,new in [("S=W/'course-rebuild-20261024'","S=W/'course-assistant-20261024'"),("['correct']==36","['correct']==12"),("['triangle_course.py','teacher_tasks.py','application_tsi_gateway.py','dashboard_server.py']","['application_tutor.py','application_tsi_gateway.py','dashboard_server.py']"),("('triangle_course.py','teacher_tasks.py','application_tsi_gateway.py','dashboard_server.py')","('application_tutor.py','application_tsi_gateway.py','dashboard_server.py')"),("('course-workbench.js','course-welcome.html','course-teacher.html')","('course-workbench.js','virtual_assistant.js')"),('before-course-rebuild-20261024-','before-virtual-assistant-20261024-'),('server-course-rebuild.log','server-virtual-assistant.log')]:
 assert old in text,old
 text=text.replace(old,new)
start=text.index('# Seed a new bank');end=text.index('log=open',start);text=text[:start]+text[end:]
(W/'deploy_virtual_assistant_20261024.py').write_text(text,encoding='utf-8')
