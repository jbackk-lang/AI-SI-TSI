from pathlib import Path
import subprocess
W=Path(__file__).resolve().parent;R=Path((str(__import__('pathlib').Path(__file__).resolve().parents[1] / 'app/dashboard')));source=W/'unified_menu.js'
node='C:/Users/jback/.cache/codex-runtimes/codex-primary-runtime/dependencies/node/bin/node.exe';subprocess.run([node,'--check',str(source)],check=True)
p=R/'course-workbench.js';text=p.read_text(encoding='utf-8');assert 'TSI_UNIFIED_MENU' not in text;text+='\n'+source.read_text(encoding='utf-8');p.write_text(text,encoding='utf-8');subprocess.run([node,'--check',str(p)],check=True)
print('Jednakowe menu odnośników i pełny wybór działów na wszystkich panelach.')
