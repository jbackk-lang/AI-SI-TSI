"""Inspect generated responses and replay independent old factual/definition tasks."""
from pathlib import Path
import json,sys,torch,time
W=Path(__file__).resolve().parent
sys.path.insert(0,(str(__import__('pathlib').Path(__file__).resolve().parents[1] / 'tsi_general')))
from joint_core import restore_joint
torch.set_num_threads(2)
O=W/'open-dialogue-2026-10-21';R=O/'run-v2'
if not (R/'report.json').exists():raise RuntimeError('Wait for completed training')
candidate_cp=torch.load(R/'candidate.pt',weights_only=True,map_location='cpu')
candidate=restore_joint(candidate_cp)
reference=torch.load(W/'joint-rehearsal-protected-v1/candidate.pt',weights_only=True,map_location='cpu')
changed=[k for k,v in candidate_cp['weights'].items() if not torch.equal(v,reference['weights'][k])]
audit={'changed_tensors':len(changed),'core_one_generator_changed':any(k.startswith('cores.0.base.') for k in changed),'core_two_generator_changed':any(k.startswith('cores.1.base.') for k in changed),'unexpected_changes':[k for k in changed if not k.startswith(('cores.0.base.','cores.1.base.')) and k!='sync_logit']}
assert not audit['unexpected_changes']
(R/'weight-audit.json').write_text(json.dumps(audit,indent=2),encoding='utf-8');print(json.dumps(audit),flush=True)
old=json.loads((W/'dual-correction-curriculum-v1/dataset.json').read_text(encoding='utf-8'))
defs=json.loads((W/'definition-training-v1/dataset.json').read_text(encoding='utf-8'))
groups={'previous_fact_test':old['previous_test'],'definitions':defs['test']}
out={};start=time.monotonic()
for name,rows in groups.items():
    answers=[]
    for r in rows:
        a=candidate.answer(r['prompt'],max_new_tokens=110)
        answers.append({**r,**a,'exact':a['text'].strip()==r['answer'].strip()})
    out[name]={'correct':sum(x['exact'] for x in answers),'total':len(answers),'outputs':answers}
    (R/'regression.json').write_text(json.dumps(out,ensure_ascii=False,indent=2),encoding='utf-8')
    print(json.dumps({'group':name,'correct':out[name]['correct'],'total':len(rows),'seconds':round(time.monotonic()-start,1)}),flush=True)
dialogues=json.loads((O/'curated.json').read_text(encoding='utf-8'))['test']
generated=[]
for r in dialogues:
    generated.append({**r,**candidate.answer(r['prompt'],max_new_tokens=110)})
(R/'all-dialogue-outputs.json').write_text(json.dumps(generated,ensure_ascii=False,indent=2),encoding='utf-8')
print(json.dumps({'dialogue_outputs':len(generated)}),flush=True)
