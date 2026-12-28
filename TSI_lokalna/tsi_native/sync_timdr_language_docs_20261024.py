"""Sync only public documentation, preserving previous local README/history."""
from pathlib import Path
import shutil,json
W=Path(__file__).resolve().parent
D=W/'publish-readmes-20261023/AI-SI-TSI'
names=['README.md','HISTORIA_TSI.md','docs/TIMDR_JEZYK_TSI_2026-10-24.md','docs/TIMDR_JEZYK_TSI_2026-10-24.json']
marker='## 2026-10-24 — TIMDR: kontrolowane generowanie i dynamika znaczenia'
section=marker+(D/'HISTORIA_TSI.md').read_text(encoding='utf-8').split(marker,1)[1]
for root in (Path('C:/Users/jback/Downloads/a/AI-SI-TSI'),Path('C:/Users/jback/Downloads/a/AI-SI-TSI-git')):
    backup=root/'archive/documentation-before-timdr-language-20261024-v1'
    backup.mkdir(parents=True,exist_ok=True)
    for name in names:
        target=root/name
        if target.exists():
            old=backup/name
            if not old.exists():old.parent.mkdir(parents=True,exist_ok=True);shutil.copy2(target,old)
        target.parent.mkdir(parents=True,exist_ok=True)
        if name=='HISTORIA_TSI.md' and target.exists():
            text=target.read_text(encoding='utf-8')
            if marker not in text:target.write_text(text+'\n\n'+section,encoding='utf-8')
        else:shutil.copy2(D/name,target)
print(json.dumps(dict(local_documentation_roots_synced=2,files_per_root=4,prior_documents_archived=True)))
