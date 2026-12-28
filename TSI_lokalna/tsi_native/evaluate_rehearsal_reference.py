"""Reference answers on the newly reserved facts, without training."""
from pathlib import Path
import json,sys,torch
W=Path(__file__).resolve().parent
sys.path.insert(0,(str(__import__('pathlib').Path(__file__).resolve().parents[1] / 'tsi_general')))
from joint_core import restore_joint
torch.set_num_threads(2);OUT=W/'joint-rehearsal-v1'
model=restore_joint(torch.load(W/'joint-core-training-v1/joint.pt',weights_only=True))
rows=json.loads((OUT/'dataset.json').read_text(encoding='utf-8'))['test'];outputs=[]
for i,r in enumerate(rows):
    a=model.answer(r['prompt'],max_new_tokens=110);outputs.append({**r,**a,'exact':a['text'].strip()==r['answer'].strip()})
    (OUT/'baseline-fresh-facts.json').write_text(json.dumps(outputs,ensure_ascii=False,indent=2),encoding='utf-8')
    if (i+1)%8==0:print(json.dumps({'baseline_completed':i+1,'correct':sum(r['exact'] for r in outputs)}),flush=True)
