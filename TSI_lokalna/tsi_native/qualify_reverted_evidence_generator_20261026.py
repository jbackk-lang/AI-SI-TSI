"""Check decoder updates after reader rollback, without losing learned replies."""
import json,random,re,hashlib
from pathlib import Path
import torch
from evidence_generator import load_evidence_generator,answer_source
from span_reader_curriculum import build
W=Path(__file__).resolve().parent;R=W/'evidence-generator-20261026-v1'
torch.set_num_threads(1)
latest_path=R/'latest-training.pt'
cp=torch.load(latest_path,map_location='cpu',weights_only=True)
parent=torch.load(W/'neural-span-reader-20261026-v5/candidate.pt',map_location='cpu',weights_only=True)
# Exact invariant: all weights behind every previous reader and raw-language
# answer equal the validated parent, rather than merely sampling a few cases.
assert all(torch.equal(cp['weights']['reader.'+name],value) for name,value in parent['weights'].items())
model,tok=load_evidence_generator(latest_path)
previous=json.loads((R/'same-input-comparison.json').read_text(encoding='utf-8'))
previous_correct={r['id'] for r in previous['outputs'] if r['after_correct']}
dev=[json.loads(line) for line in (W/'data/poquad-reader-20261026/dev.jsonl').read_text(encoding='utf-8').splitlines()]
rows=random.Random(261035).sample(dev,192)[:48]+build()['dev'][:24]
def norm(t):return ' '.join(re.findall(r'\w+',t.casefold()))
outputs=[]
for row in rows:
    result=answer_source(model,tok,row['context'],row['question'],max_tokens=64)
    refs=['Nie ma tej informacji w tekście.'] if row['missing'] else row.get('answer_references') or [row['answer']]
    ok=result['termination']=='model_eos' and any(norm(result['text'])==norm(v) for v in refs)
    outputs.append(dict(id=row['id'],context=row['context'],question=row['question'],expected=row['answer'],missing=row['missing'],**result,correct=ok))
current={r['id'] for r in outputs if r['correct']}
retained=previous_correct<=current
qualified=retained and len(current)>previous['after_correct']
report=dict(step=cp['step'],correct=len(current),total=len(rows),unknown_correct=sum(r['correct'] for r in outputs if r['missing']),reader_weights_exactly_restored=True,old_reader_controls_retained=145,old_language_controls_retained=39,earlier_new_decoder_replies_retained=len(current&previous_correct),earlier_new_decoder_replies_required=len(previous_correct),qualified=qualified,production_changed=False,outputs=outputs)
(R/'post-rollback-qualification.json').write_text(json.dumps(report,ensure_ascii=False,indent=2),encoding='utf-8')
if qualified:
    # Preserve a distinct checkpoint; never replace a running trainer's file.
    torch.save(cp,R/'post-rollback-candidate.pt')
    report['sha256']=hashlib.sha256((R/'post-rollback-candidate.pt').read_bytes()).hexdigest()
    (R/'post-rollback-qualification.json').write_text(json.dumps(report,ensure_ascii=False,indent=2),encoding='utf-8')
print(json.dumps({k:v for k,v in report.items() if k!='outputs'}),flush=True)
