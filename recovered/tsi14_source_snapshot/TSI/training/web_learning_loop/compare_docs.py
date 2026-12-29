import subprocess,difflib
from pathlib import Path
p=Path(r'C:/Users/jback/Documents/Codex/2026-10-07/sp/work/tsi-public-docs')
a=subprocess.check_output(['git','show','origin/main:README.md'],cwd=p).decode('utf-8-sig').splitlines()
b=subprocess.check_output(['git','show','6ace021:README.md'],cwd=p).decode('utf-8-sig').splitlines()
print('\n'.join(difflib.unified_diff(a,b,fromfile='remote',tofile='update',n=2)))
