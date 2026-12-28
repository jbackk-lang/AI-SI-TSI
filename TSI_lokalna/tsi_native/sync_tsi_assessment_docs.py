from pathlib import Path
import json,hashlib
W=Path(__file__).resolve().parent;P=W/'publish-readmes-20261023/AI-SI-TSI'
section=(W/'tsi-assessment-history-section.md').read_text(encoding='utf-8')
marker='## 23 października 2026 — wspólny dekoder, źródła i równowaga powtórek'
roots=[Path('C:/Users/jback/Downloads/a/AI-SI-TSI'),Path('C:/Users/jback/Downloads/a/AI-SI-TSI-git')]
records=[]
for root in roots:
    if root.resolve()!=root:raise RuntimeError('Unexpected documentation root')
    current=root/'README.md'
    old=current.read_text(encoding='utf-8-sig')
    backup=root/'docs/archiwum/README_lokalny_przed_ocena_2026-10-23.md'
    backup.parent.mkdir(parents=True,exist_ok=True)
    if not backup.exists():backup.write_text(old,encoding='utf-8')
    names=['README.md','docs/OCENA_TSI_2026-10-23.md','docs/POMIAR_TSI_2026-10-23.json','docs/archiwum/README_przed_ocena_2026-10-23.md']
    for name in names:
        target=root/name;target.parent.mkdir(parents=True,exist_ok=True)
        target.write_bytes((P/name).read_bytes())
    history=root/'HISTORIA_TSI.md'
    existing=history.read_text(encoding='utf-8-sig') if history.exists() else '# Historia TSI\n'
    if marker not in existing:history.write_text(existing.rstrip()+section+'\n',encoding='utf-8')
    assert hashlib.sha256(current.read_bytes()).hexdigest()==hashlib.sha256((P/'README.md').read_bytes()).hexdigest()
    records.append({'root':str(root),'readme_synchronized':True,'previous_history_preserved':True})
(W/'tsi-docs-local-sync-20261023.json').write_text(json.dumps(records,ensure_ascii=False,indent=2),encoding='utf-8')
print(json.dumps(records,ensure_ascii=False))
