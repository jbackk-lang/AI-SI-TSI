from pathlib import Path
import subprocess
W=Path(__file__).resolve().parent
R=Path((str(__import__('pathlib').Path(__file__).resolve().parents[1] / 'app')))
source=(W/'unified_menu.js').read_text(encoding='utf-8')
p=R/'dashboard/course-workbench.js'
old=p.read_text(encoding='utf-8')
marker="(()=>{'use strict';if(window.TSI_UNIFIED_MENU)return;"
assert old.count(marker)==1
p.write_text(old[:old.index(marker)]+source,encoding='utf-8')
(R/'dashboard/unified-menu.js').write_text(source,encoding='utf-8')
p=R/'dashboard_server.py';s=p.read_text(encoding='utf-8')
if "files['/unified-menu.js']" not in s:
 s=s.replace("  files['/course-workbench.js']", "  files['/unified-menu.js']=('dashboard/unified-menu.js','text/javascript; charset=utf-8')\n  files['/course-workbench.js']")
p.write_text(s,encoding='utf-8')
p=R/'protected_login.py';s=p.read_text(encoding='utf-8')
if '/unified-menu.js' not in s:
 s=s.replace('</script></html>', '</script><script src="/unified-menu.js"></script></html>')
 s=s.replace('<main><label>PL / EN', '<main style="max-width:1100px"><label>PL / EN')
p.write_text(s,encoding='utf-8')
subprocess.run(['C:/Users/jback/.cache/codex-runtimes/codex-primary-runtime/dependencies/node/bin/node.exe','--check',str(R/'dashboard/course-workbench.js')],check=True)
print('Wspólne menu wraz z panelem chronionym; aktywna pozycja śledzi zmianę tematu.')
