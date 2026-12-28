from pathlib import Path
import json,hashlib,shutil
W=Path(__file__).resolve().parent;R=W/'reader-mood-disambiguation-20261024-v1'
ROOT=Path((str(__import__('pathlib').Path(__file__).resolve().parents[1] / 'tsi_general')))
protocol=json.loads((R/'protocol.json').read_text(encoding='utf-8'))
checks=json.loads((R/'results.json').read_text(encoding='utf-8'))
context=json.loads((R/'context-results.json').read_text(encoding='utf-8'))
assert checks['correct']==checks['total']==116 and context['previous_semantic_correct']==7
B=ROOT/'archive/before-reader-context-20261024-v1';B.mkdir(parents=True,exist_ok=True)
files={'case_frame_parser.py':R/'candidate.py','meaning_solver.py':R/'candidate_meaning.py',
       'linguistic_entity_context.py':W/'linguistic_entity_context.py',
       'timdr_language_observers.py':W/'timdr_language_observers.py'}
for name,source in files.items():
    target=ROOT/name
    if name in ('case_frame_parser.py','meaning_solver.py'):
        expected=protocol['before_sha256' if name=='case_frame_parser.py' else 'meaning_before_sha256']
        oldhash=hashlib.sha256(target.read_bytes()).hexdigest()
        if oldhash!=expected and target.read_bytes()!=source.read_bytes():raise ValueError('Target changed since test')
    compile(source.read_text(encoding='utf-8'),name,'exec')
    if target.exists() and not (B/name).exists():shutil.copy2(target,B/name)
    shutil.copy2(source,target)
    assert target.read_bytes()==source.read_bytes()
(R/'deployment.json').write_text(json.dumps(dict(files=list(files),weights_changed=False,
    previous_semantic_controls='7/7',extended_contextual_checks='116/116'),indent=2),encoding='utf-8')
print(json.dumps(dict(deployed=len(files),weights_changed=False)))
