from pathlib import Path
import hashlib,json,sys
root=Path(__file__).resolve().parent;app=root/'app'
manifest=json.loads((app/'code/manager/artifacts/protected_sources.json').read_text(encoding='utf-8'))
for name,digest in manifest.items():
    if hashlib.sha256((app/name).read_bytes()).hexdigest()!=digest:raise SystemExit('Checksum mismatch: '+name)
active=json.loads((app/'code/manager/active_manager.json').read_text(encoding='utf-8'))
if hashlib.sha256((app/active['checkpoint']).read_bytes()).hexdigest()!=active['sha256']:raise SystemExit('Active manager checksum mismatch')
print(f'OK: {len(manifest)} protected files and active manager. Python: {sys.executable}')
