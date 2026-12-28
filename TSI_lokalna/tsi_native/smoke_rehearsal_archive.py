"""Reload the local archive and repeat the eight regression cases, no hints."""
from pathlib import Path
import importlib.util,json,torch,hashlib
W=Path(__file__).resolve().parent
archive=Path((str(__import__('pathlib').Path(__file__).resolve().parents[1] / 'tsi_general/training/joint-rehearsal-2026-10-21')))
torch.set_num_threads(2)
spec=importlib.util.spec_from_file_location('rehearsal_archive_loader',archive/'code/load_model.py')
loader=importlib.util.module_from_spec(spec);spec.loader.exec_module(loader)
model=loader.load_model();rows=json.loads((W/'dual-correction-curriculum-v1/dataset.json').read_text(encoding='utf-8'))['previous_test']
outputs=[]
for r in rows:
    a=model.answer(r['prompt'],max_new_tokens=110)
    outputs.append({**r,**a,'exact':a['text'].strip()==r['answer'].strip()})
    assert a['active_cores']==[1,2]
result={'correct':sum(r['exact'] for r in outputs),'n':len(rows),'outputs':outputs,'parameters':sum(p.numel() for p in model.parameters()),'sha256':hashlib.sha256((archive/'artifacts/model.pt').read_bytes()).hexdigest(),'without_hints':True}
(W/'joint-rehearsal-protected-v1/archive-reload.json').write_text(json.dumps(result,ensure_ascii=False,indent=2),encoding='utf-8')
assert result['correct']==8,result
print(json.dumps({k:v for k,v in result.items() if k!='outputs'}),flush=True)
