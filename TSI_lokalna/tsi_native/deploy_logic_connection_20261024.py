"""Back up and deploy only the three tested logic integration sources."""
from pathlib import Path
import hashlib,json,shutil
W=Path(__file__).resolve().parent
APP=Path((str(__import__('pathlib').Path(__file__).resolve().parents[1] / 'tsi_general')))
R=W/'logic-connection-20261024-v1'
B=APP/'archive/logic-connection-before-20261024-v1'
B.mkdir(parents=True,exist_ok=True)
records=[]
for name in ('learned_logic_reader.py','learned_logic_kernel.py','learned_logic_service.py'):
    source=W/name;target=APP/name
    compile(source.read_text(encoding='utf-8'),name,'exec')
    backup=B/name
    if target.exists() and not backup.exists():shutil.copy2(target,backup)
    shutil.copy2(source,target)
    assert target.read_bytes()==source.read_bytes()
    records.append(dict(file=name,sha256=hashlib.sha256(target.read_bytes()).hexdigest(),previous_file_backed_up=backup.exists()))
(R/'deployment.json').write_text(json.dumps(dict(files=records,operator_weights_changed=False,decoder_weights_changed=False),indent=2),encoding='utf-8')
print(json.dumps(dict(deployed_files=len(records),weights_changed=False)))
