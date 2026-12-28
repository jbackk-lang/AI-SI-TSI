"""Actual TSI attempts: error-only feedback, no reference output substitution."""
from pathlib import Path
import json,time,torch
from research_model_runtime import load_timdr_research_runtime
from timdr_language_observers import temporal_context,temporal_observer
from logical_rehearsal_cases import grade
from temporal_paraphrase_curriculum import build
W=Path(__file__).resolve().parent;R=W/'timdr-language-20261024-v1'
torch.set_num_threads(1)
runtime,guard,provenance=load_timdr_research_runtime(temporal_observer,'latest_trained')
known=json.loads((W/'consolidation-20261024-v1/hours-8.json').read_text(encoding='utf-8'))
known=[r for r in known if not r.get('hint')][:4]
fresh=build()['test']
protocol=json.loads((R/'protocol.json').read_text(encoding='utf-8'))
protocol['neural_probe']=dict(known_count=len(known),fresh_count=len(fresh),
    selection='First 4 no-hint known questions and all 16 held-out temporal questions; original 8 results retained',
    context_source='Explicit dataset event matrices; input prose comprehension not measured by this observer',
    checkpoint_sha256=provenance['loaded_sha256'])
(R/'controlled-protocol.json').write_text(json.dumps(protocol,ensure_ascii=False,indent=2),encoding='utf-8')
saved=R/'neural-controlled-probe.json'
rows=json.loads(saved.read_text(encoding='utf-8'))['rows'] if saved.exists() else []
if saved.exists():
    assert json.loads(saved.read_text(encoding='utf-8'))['checkpoint_sha256']==provenance['loaded_sha256']
    backup=R/'neural-controlled-probe-first-8.json'
    if not backup.exists():backup.write_bytes(saved.read_bytes())
for group,cases in [('known',known),('held_out',fresh)]:
    for i,r in enumerate(cases):
        if any(old['group']==group and old['prompt']==r['prompt'] for old in rows):continue
        start=time.monotonic()
        result=runtime.answer(r['prompt'],temporal_context(r['frame']),max_revisions=1,max_new_tokens=48)
        first=result['timdr_revision']['attempts'][0]['generation']
        before=bool(grade(r,first['text'],first['ended_with_eos']))
        after=bool(grade(r,result['text'],result['ended_with_eos']))
        rows.append(dict(group=group,prompt=r['prompt'],expected_for_evaluation_only=r['answer'],
            original=first['text'],selected=result['text'],before_correct=before,after_correct=after,
            seconds=round(time.monotonic()-start,3),result=result))
        (R/'neural-controlled-probe.partial.json').write_text(json.dumps(rows,ensure_ascii=False,indent=2),encoding='utf-8')
        print(json.dumps(dict(group=group,index=i+1,before=before,after=after,original=first['text'],selected=result['text']),ensure_ascii=False),flush=True)
guard.verify()
summary={group:dict(total=sum(r['group']==group for r in rows),
    before_correct=sum(r['before_correct'] for r in rows if r['group']==group),
    after_correct=sum(r['after_correct'] for r in rows if r['group']==group),
    verified=sum(r['result']['timdr_language']['verified'] for r in rows if r['group']==group))
    for group in ('known','held_out')}
assert all(not r['before_correct'] or r['after_correct'] for r in rows)
out=dict(summary=summary,rows=rows,checkpoint_sha256=provenance['loaded_sha256'],
    weights_changed=False,teacher_used_for_answers=False,input_frames_preprovided=True,
    regression_on_initially_correct=sum(r['before_correct'] and not r['after_correct'] for r in rows))
(R/'neural-controlled-probe.json').write_text(json.dumps(out,ensure_ascii=False,indent=2),encoding='utf-8')
print(json.dumps(summary),flush=True)
