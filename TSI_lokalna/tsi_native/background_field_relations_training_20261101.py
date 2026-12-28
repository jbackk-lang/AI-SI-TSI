"""Bounded lexical-input trial and independent checks; no recurring schedule."""
import json,os,sys,runpy
from pathlib import Path
root=Path(__file__).parent
out=(root/'context-field-relations-training-20261101.stdout.log').open('a',encoding='utf-8',buffering=1)
err=(root/'context-field-relations-training-20261101.stderr.log').open('a',encoding='utf-8',buffering=1)
sys.stdout=out;sys.stderr=err;os.dup2(out.fileno(),1);os.dup2(err.fileno(),2)
target=root/'tsi_rebuild_20261028/runs/context-field-relations-8m-20261101-1'
if target.exists():raise RuntimeError('Trial already exists: inspect its results before another run')
sys.argv=[str(root/'train_context_spans_20261101.py'),'--paired','--lexical-matrix','--field-relations']
runpy.run_path(sys.argv[0],run_name='__main__')
import torch
from context_span_reader_20261101 import load_student,read_source,assess
from source_context_curriculum_20261101 import assessment_cases
from tsi_rebuild_20261028.snapshots import SnapshotQueue,_json
torch.set_num_threads(2)
model=load_student(SnapshotQueue(target/'snapshots').load());model.eval()
model.disable_lexical_features=True
_json(target/'lexical-features-disabled-assessment.json',assess(model,assessment_cases()))
model.disable_lexical_features=False
page=json.loads((root.parent/'tsi-procedure-routing-20261101/live-network-result.json').read_text(encoding='utf-8'))
lines=page['answer'].splitlines()
prep=next(line for line in lines if line.startswith('Czas przygotowania:'))
cook=next(line for line in lines if line.startswith('Czas gotowania'))
cases=[('Ile trwa przygotowanie?',prep,'20 minut'),('Ile trwa gotowanie?',cook,'1 godzina 30 minut'),
       ('Ile trwa gotowanie?',prep,None),('Ile trwa przygotowanie?',cook,None)]
results=[]
for question,context,expected in cases:
 result=read_source(model,question,context)
 exact=result.get('status')=='not_found' if expected is None else result.get('status')=='read' and result.get('text')==expected
 results.append(dict(question=question,context=context,expected=expected,source=page['sources'][0]['url'],result=result,exact=exact))
report=dict(exact=sum(r['exact'] for r in results),total=4,outputs=results,source_kind='actually_retrieved_public_page',expected_answers_sent_to_inference=False,weights_modified=False)
_json(target/'real-web-context-assessment.json',report)
print(json.dumps(dict(event='real_source_test',exact=report['exact'],total=4)),flush=True)
