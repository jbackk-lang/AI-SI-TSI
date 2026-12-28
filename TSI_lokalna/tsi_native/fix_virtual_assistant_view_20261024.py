from pathlib import Path
import shutil,subprocess
W=Path(__file__).resolve().parent;R=Path((str(__import__('pathlib').Path(__file__).resolve().parents[1] / 'app/dashboard')))
subprocess.run(['C:/Users/jback/.cache/codex-runtimes/codex-primary-runtime/dependencies/node/bin/node.exe','--check',str(W/'virtual_assistant.js')],check=True)
shutil.copy2(W/'virtual_assistant.js',R/'virtual_assistant.js')
shutil.copy2(W/'virtual_assistant.js',R/'virtual-assistant.js')
p=R/'course-workbench.js';text=p.read_text(encoding='utf-8').replace("frame.src='/lekcje';","frame.src='/lekcje#tsi-teacher-embedded';");p.write_text(text,encoding='utf-8')
print('Poprawiono zgodność okienka z przeglądarką w aplikacji.')
