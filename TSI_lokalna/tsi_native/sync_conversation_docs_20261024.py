"""Copy only explicitly listed documentation and archive prior local copies."""
from pathlib import Path
import json,shutil
W=Path(__file__).resolve().parent;D=W/'publish-readmes-20261023/AI-SI-TSI'
names=json.loads((W/'conversation-document-files.json').read_text(encoding='utf-8'))
marker='## 2026-10-24 — przebudowa rozmowy, skróty i zdania złożone'
entry=marker+(D/'HISTORIA_TSI.md').read_text(encoding='utf-8').split(marker,1)[1]
for root in [Path('C:/Users/jback/Downloads/a/AI-SI-TSI'),Path('C:/Users/jback/Downloads/a/AI-SI-TSI-git')]:
    backup=root/'archive/documentation-before-dialogue-rebuild-20261024-v1'
    for name in names:
        source=D/name;target=root/name;old=backup/name
        if target.exists() and not old.exists():old.parent.mkdir(parents=True,exist_ok=True);shutil.copy2(target,old)
        target.parent.mkdir(parents=True,exist_ok=True)
        if name=='HISTORIA_TSI.md' and target.exists():
            text=target.read_text(encoding='utf-8')
            if marker in text:text=text.split(marker,1)[0].rstrip()
            target.write_text(text+'\n\n'+entry,encoding='utf-8')
        else:shutil.copy2(source,target)
print(json.dumps(dict(local_documentation_copies=2,files_each=len(names),old_documents_preserved=True)))
