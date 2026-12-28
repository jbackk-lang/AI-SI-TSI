"""Combine qualified native alignment weights with the replayed input reader."""
from pathlib import Path
import hashlib,json,shutil
W=Path(__file__).resolve().parent;root=W/'language-foundation-20261024-v1';R=root/'history-memory-2';R.mkdir(exist_ok=True)
assert not (R/'generator-result.json').exists(),'Preserve candidate history'
native=root/'reader-generator-alignment-2';record=json.loads((native/'generator-result.json').read_text(encoding='utf-8'))
assert record['protected_exact']==48 and record['core_exact']==record['focus_exact']==8
path=native/record['checkpoint'];assert hashlib.sha256(path.read_bytes()).hexdigest()==record['sha256']
reader_folder=root/'history-dependent-1/reader-training-v3';reader_record=json.loads((reader_folder/'result.json').read_text(encoding='utf-8'))
assert reader_record['old_retained']==686 and reader_record['selected_step']>0
shutil.copy2(path,R/'candidate.pt');shutil.copy2(reader_folder/'reader.pt',R/'reader.pt')
reader_sha=hashlib.sha256((R/'reader.pt').read_bytes()).hexdigest();assert reader_sha==reader_record['sha256']
provenance=dict(checkpoint='reader.pt',sha256=reader_sha,old_retained=686,old_total=686,
    new_teaching_correct=reader_record['new_correct'],new_teaching_total=reader_record['new_training_examples'],
    qualification='pending actual end-to-end replies')
(R/'reader-provenance.json').write_text(json.dumps(provenance,indent=2),encoding='utf-8')
record.update(checkpoint='candidate.pt',reader_sha256=reader_sha,combined_candidate=True,default_deployed=False)
(R/'generator-result.json').write_text(json.dumps(record,indent=2),encoding='utf-8')
print(json.dumps(dict(native_sha256=record['sha256'],reader_sha256=reader_sha,protected=56,new_reader_old_retained=686)),flush=True)
