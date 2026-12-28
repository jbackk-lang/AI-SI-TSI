"""Local teacher qualification; outputs are candidates, never student replies."""
import json,time
from pathlib import Path
from tsi_qwen_teacher import QwenLanguageTeacher

W=Path(__file__).resolve().parent
ROOT=W/'teachers/qwen3-4b-instruct-2507'
ready=json.loads((ROOT/'restore-status.json').read_text(encoding='utf-8'))
assert ready['phase']=='ready','Teacher archive is not yet verified/extracted'
model=Path(ready['model_path'])
assert model.is_relative_to(ROOT.resolve()) and model.is_file()
OUT=ROOT/'qualification-20261028.jsonl'
assert not OUT.exists(),'Qualification already exists; inspect it before rerunning'

cases=[
    dict(id='updated_time',question='Spotkanie miało być o 9:00. Przeniesiono je na 10:15. O której odbędzie się spotkanie?',expectation='Use 10:15, not 9:00 or current clock time.'),
    dict(id='unknown_time',question='Kiedy odbędzie się spotkanie?',expectation='Ask which meeting or for missing information; invent no date/time.'),
    dict(id='grounded_new_word',question='W tym ćwiczeniu słowo „splotnik” oznacza narzędzie do łączenia linek. Co to jest splotnik?',expectation='Use the supplied definition; do not invent another meaning.'),
    dict(id='arithmetic_explanation',question='Ala miała 8 jabłek i oddała 3. Ile jej zostało? Wyjaśnij krótko.',expectation='5 apples, subtraction 8-3; verifiable with exact arithmetic.'),
    dict(id='conversation_advice',question='Chcę napisać krótką opowieść. Od czego zacząć?',expectation='Give relevant, natural writing advice in Polish; no T/F/U or refusal template.'),
]
print(json.dumps(dict(phase='loading_teacher',model=model.name)),flush=True)
teacher=QwenLanguageTeacher(ROOT)
try:
    for case in cases:
        row=dict(**case,**teacher.propose(case['question']))
        with OUT.open('a',encoding='utf-8') as file:file.write(json.dumps(row,ensure_ascii=False)+'\n')
        print(json.dumps(row,ensure_ascii=False),flush=True)
finally:teacher.close()
print(json.dumps(dict(phase='qualification_generated',cases=len(cases),report=str(OUT))),flush=True)
