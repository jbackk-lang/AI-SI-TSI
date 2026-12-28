"""Deploy only qualified reader/composer changes; keep accepted weights."""
from pathlib import Path
import json,hashlib,shutil
W=Path(__file__).resolve().parent;R=W/'compound-reader-20261024-v1';APP=Path((str(__import__('pathlib').Path(__file__).resolve().parents[1] / 'tsi_general')))
report=json.loads((R/'report.json').read_text(encoding='utf-8'))
for category in ['compounds','atomic_regression','semantic_regression','multi_clause_generation']:
    assert report[category]['correct']==report[category]['total']
assert all(report['link_controls'].values())
endings=json.loads((W/'sentence-endings-20261024-v1/report.json').read_text(encoding='utf-8'))
assert endings['segmentation']['correct']==24 and endings['token_roundtrip']['exact']==54
protocol=json.loads((R/'protocol.json').read_text(encoding='utf-8'))
files={name:R/name for name in protocol['files']}
files.update({name:W/name for name in ['compound_sentence_matrix.py','sentence_boundaries.py','timdr_language.py','timdr_phrase_controller.py','timdr_language_observers.py','timdr_language_service.py']})
for name,source in files.items():
    compile(source.read_text(encoding='utf-8'),name,'exec')
    if name in protocol['files']:
        actual=hashlib.sha256((APP/name).read_bytes()).hexdigest()
        assert actual==protocol['files'][name]['before_sha256'] or (APP/name).read_bytes()==source.read_bytes(),name
backup=APP/'archive/before-compound-reader-20261024-v1';backup.mkdir(parents=True,exist_ok=True)
for name in files:
    if (APP/name).exists() and not (backup/name).exists():shutil.copy2(APP/name,backup/name)
for name,source in files.items():shutil.copy2(source,APP/name)
record=dict(files={name:hashlib.sha256((APP/name).read_bytes()).hexdigest() for name in files},
    weights_changed=False,native_conversation_variant_deployed=False,previous_files_archived=True)
(R/'deployment.json').write_text(json.dumps(record,indent=2),encoding='utf-8')
print(json.dumps(dict(deployed=len(files),weights_changed=False)))
