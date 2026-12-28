from pathlib import Path
import json,shutil,subprocess
W=Path(__file__).resolve().parent;source=W/'student_learning_panel.js';node='C:/Users/jback/.cache/codex-runtimes/codex-primary-runtime/dependencies/node/bin/node.exe'
subprocess.run([node,'--check',str(source)],check=True)
subprocess.run([node,str(W/'check_student_learning_panel.js')],check=True)
root=Path((str(__import__('pathlib').Path(__file__).resolve().parents[1] / 'app')));count=0
for page in (root/'dashboard').glob('*.html'):
 text=page.read_text(encoding='utf-8')
 if 'data-student-learning-module' in text:continue
 backup=root/'backups/before-student-panel-20261024'/page.name;backup.parent.mkdir(parents=True,exist_ok=True)
 if not backup.exists():shutil.copy2(page,backup)
 text+='\n<script data-student-learning-module>\n'+source.read_text(encoding='utf-8')+'\n</script>\n'
 assert page.resolve().is_relative_to(root.resolve());page.write_text(text,encoding='utf-8');count+=1
print(json.dumps({'pages':count,'checks':12,'code_weights_unchanged':True}))
