from pathlib import Path
import shutil
W=Path(__file__).resolve().parent;P=W/'publish-readmes-20261023'
for name in ('TSI-MUZ','TSI-math-validator-5'):
 D=P/name;names=['README.md','docs/PAMIEC_TSI_2026-10-24.md','docs/HISTORIA_PAMIECI_2026-10-24.md','docs/archiwum/README_before_memory_2026-10-24.md']
 if name=='TSI-math-validator-5':
  screenshot='docs/tsi-memory-panel-2026-10-24.png'
  shutil.copy2(W/'application-memory-20261024/validator-memory-panel.png',D/screenshot)
  readme=D/'README.md';text=readme.read_text(encoding='utf-8')
  marker='![Panel rozmowy i pamięci TSI]'
  if marker not in text:text+='\n\n'+marker+'(https://raw.githubusercontent.com/jbackk-lang/TSI-math-validator-5/main/'+screenshot+')\n'
  readme.write_text(text,encoding='utf-8');names.append(screenshot)
 root=Path('C:/Users/jback/Downloads/a')/name
 for filename in names:
  target=root/filename;assert target.resolve().is_relative_to(root.resolve())
  if target.exists():
   backup=root/'backups/documentation-before-memory-20261024'/filename
   if not backup.exists():backup.parent.mkdir(exist_ok=True,parents=True);shutil.copy2(target,backup)
  target.parent.mkdir(parents=True,exist_ok=True);shutil.copy2(D/filename,target)
 print(name+': lokalna dokumentacja uaktualniona.')
