from pathlib import Path
import json,shutil,subprocess
W=Path(__file__).resolve().parent;panel=(W/'application_memory_panel.html').read_text(encoding='utf-8')
script=W/'application-memory-20261024/panel-check.js';script.write_text(panel.split('<script>',1)[1].split('</script>',1)[0],encoding='utf-8')
node='C:/Users/jback/.cache/codex-runtimes/codex-primary-runtime/dependencies/node/bin/node.exe'
subprocess.run([node,'--check',str(script)],check=True)
for name in ['TSI-MUZ','TSI-math-validator-5']:
 root=Path('C:/Users/jback/Downloads/a')/name;count=0
 for page in (root/'dashboard').glob('*.html'):
  text=page.read_text(encoding='utf-8')
  if 'id="tsi-application-dialogue"' in text:continue
  backup=root/'backups/before-memory-panel-20261024'/page.name;backup.parent.mkdir(parents=True,exist_ok=True)
  if not backup.exists():shutil.copy2(page,backup)
  if '</body>' in text:text=text.replace('</body>',panel+'\n</body>',1)
  elif '</html>' in text:text=text.replace('</html>',panel+'\n</html>',1)
  else:text=text+'\n'+panel
  assert page.resolve().is_relative_to(root.resolve());page.write_text(text,encoding='utf-8');count+=1
 print(json.dumps({'application':name,'additional_pages':count}),flush=True)
