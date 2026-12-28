"""Keep a qualified reader proposal separate until real answer checks finish."""
from pathlib import Path
import hashlib,json,shutil
W=Path(__file__).resolve().parent;root=W/'language-foundation-20261024-v1'
training=root/'history-dependent-1/reader-training';R=root/'history-memory-1';R.mkdir(exist_ok=True)
assert not (R/'generator-result.json').exists(),'Preserve previous candidate'
history=json.loads((training/'history.json').read_text(encoding='utf-8'));last=history[-1]
assert last['step']==500 and last['old_correct']==last['old_total']
parent=root/'current-query-memory-1';record=json.loads((parent/'generator-result.json').read_text(encoding='utf-8'))
shutil.copy2(parent/record['checkpoint'],R/'candidate.pt')
shutil.copy2(training/'checking.pt',R/'reader.pt')
reader_sha=hashlib.sha256((R/'reader.pt').read_bytes()).hexdigest()
(R/'reader-provenance.json').write_text(json.dumps(dict(checkpoint='reader.pt',sha256=reader_sha,
    training_updates=500,old_recognitions_retained=last['old_correct'],old_recognitions_total=last['old_total'],
    new_teaching_correct=last['new_correct'],new_teaching_total=last['new_total'],
    actual_answer_qualification='pending'),indent=2),encoding='utf-8')
record.update(checkpoint='candidate.pt',reader_changed=True,reader_sha256=reader_sha,qualification='pending actual replies',default_deployed=False)
assert hashlib.sha256((R/'candidate.pt').read_bytes()).hexdigest()==record['sha256']
(R/'generator-result.json').write_text(json.dumps(record,indent=2),encoding='utf-8')
print(json.dumps(dict(reader_sha256=reader_sha,old_correct=last['old_correct'],new_correct=last['new_correct'],actual_answers_pending=True)),flush=True)
