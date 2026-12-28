from pathlib import Path
W=Path(__file__).resolve().parent
text=(W/'deploy_virtual_assistant_20261024.py').read_text(encoding='utf-8')
text=text.replace("S=W/'course-assistant-20261024'","S=W/'ai-login-20261024'")
text=text.replace("['correct']==12","['correct']>=18")
text=text.replace("['application_tutor.py','application_tsi_gateway.py','dashboard_server.py']","['ai_access.py','protected_login.py','dashboard_server.py']")
text=text.replace("('application_tutor.py','application_tsi_gateway.py','dashboard_server.py')","('ai_access.py','protected_login.py','dashboard_server.py')")
text=text.replace("('course-workbench.js','virtual_assistant.js')","('course-workbench.js','virtual_assistant.js','ai_settings.js','protected_panel_locale.js')")
text=text.replace('before-virtual-assistant-20261024-','before-ai-login-20261024-').replace('server-virtual-assistant.log','server-ai-login.log')
(W/'deploy_ai_login_20261024.py').write_text(text,encoding='utf-8')
