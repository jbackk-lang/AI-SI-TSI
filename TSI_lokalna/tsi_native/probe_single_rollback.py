"""Check the preserved pre-training single path before choosing a rollback."""
from pathlib import Path
import json,sys,torch
W=Path(__file__).resolve().parent
sys.path.insert(0,(str(__import__('pathlib').Path(__file__).resolve().parents[1] / 'tsi_general')))
from joint_core import restore_joint
torch.set_num_threads(2);OUT=W/'joint-core-training-v1'
model=restore_joint(torch.load(W/'definition-training-v1/candidate.pt',weights_only=True))
model.coupling_enabled=False
rows=json.loads((W/'dual-correction-curriculum-v1/dataset.json').read_text(encoding='utf-8'))['previous_test']
outputs=[]
for r in rows:
    a=model.answer(r['prompt'],max_new_tokens=110)
    outputs.append({**r,**a,'exact':a['text'].strip()==r['answer'].strip()})
(OUT/'rollback-single-previous-errors.json').write_text(json.dumps(outputs,ensure_ascii=False,indent=2),encoding='utf-8')
print(json.dumps({'rollback_single_correct':sum(r['exact'] for r in outputs),'n':len(outputs)}),flush=True)
