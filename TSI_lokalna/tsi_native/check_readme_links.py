import re
from pathlib import Path
for root in ['ai-si-public-docs','tsi-public-docs']:
 p=Path('work')/root; text=(p/'README.md').read_text(encoding='utf-8-sig');missing=[]
 for url in re.findall(r'\]\(([^)]+)\)',text):
  if '://' not in url and not url.startswith('#') and not (p/url.split('#')[0]).exists():missing.append(url)
 print(root,'missing README targets:',missing)
