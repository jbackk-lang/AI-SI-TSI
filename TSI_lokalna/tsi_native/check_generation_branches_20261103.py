"""Locate first free-generation error and compare learned copy/vocabulary lanes.

Teacher prefixes are diagnostics only. No reference is supplied to free generation.
No weights, optimizer, runtime configuration or saved head are modified.
"""
import json
from pathlib import Path
import torch
from dialogue_generator_20261101 import pack,logits,generate
from context_span_reader_20261101 import load_student
from tsi_rebuild_20261028.core import encode,EOS
from tsi_rebuild_20261028.learning_head import head_run
from tsi_rebuild_20261028.snapshots import SnapshotQueue
ROOT=Path(__file__).resolve().parent

def main():
    torch.set_num_threads(1);run=head_run()
    folder=ROOT/'tsi_rebuild_20261028/runs'/run
    model=load_student(SnapshotQueue(folder/'snapshots').load()).eval()
    assessment=json.loads((folder/'assessment.json').read_text(encoding='utf-8'))
    rows=[dict(r,group=g) for g in ('after','after_known_intents','after_unseen') for r in assessment[g]['outputs']]
    source,prefix,target=pack(rows,'cpu');captured={}
    handles=[model.dialogue_copy_gate.register_forward_hook(lambda m,a,o:captured.update(gate=o.detach().sigmoid())),
             model.dialogue_output.register_forward_hook(lambda m,a,o:captured.update(vocabulary=o.detach()))]
    with torch.no_grad():
        try:lp=logits(model,source,prefix)
        finally:
            for handle in handles:handle.remove()
        vocabulary=captured['vocabulary'].log_softmax(-1)
        gate=captured['gate']
        hook=model.dialogue_copy_gate.register_forward_hook(lambda m,a,o:torch.full_like(o,-30.))
        try:head_only=generate(model,[r['source'] for r in rows],max_tokens=112)
        finally:hook.remove()
    details=[]
    for i,(row,head) in enumerate(zip(rows,head_only)):
        expected=encode(row['answer'])+[EOS];actual=encode(row['text'])
        if row['termination']=='model_eos':actual.append(EOS)
        first=next((j for j,t in enumerate(expected) if j>=len(actual) or actual[j]!=t),None)
        point=None
        if first is not None:
            correct=expected[first];mixed_top=int(lp[i,first].argmax());head_top=int(vocabulary[i,first].argmax())
            point=dict(byte_position=first,reference_token=correct,mixed_top=mixed_top,vocabulary_top=head_top,
                copy_gate=float(gate[i,first,0]),mixed_correct_probability=float(lp[i,first,correct].exp()),
                vocabulary_correct_probability=float(vocabulary[i,first,correct].exp()),
                vocabulary_top_correct=head_top==correct,mixed_top_correct=mixed_top==correct)
        details.append(dict(group=row['group'],source=row['source'],reference=row['answer'],
            normal=row['text'],normal_exact=row['exact'],vocabulary_only=head['text'],
            vocabulary_only_exact=head['text']==row['answer'],first_divergence=point,
            teacher_prefix_argmax_accuracy=float(((lp[i].argmax(-1)==target[i])&(target[i]>=0)).sum()/(target[i]>=0).sum())))
    wrong=[r for r in details if not r['normal_exact']]
    report=dict(run=run,rows=details,normal_exact=sum(r['normal_exact'] for r in details),
        vocabulary_only_exact=sum(r['vocabulary_only_exact'] for r in details),total=len(details),
        errors_with_correct_vocabulary_top=sum(r['first_divergence'] is not None and r['first_divergence']['vocabulary_top_correct'] for r in wrong),
        errors_in_both_lanes=sum(r['first_divergence'] is not None and not r['first_divergence']['vocabulary_top_correct'] for r in wrong),
        runtime_changed=False,weights_updated=False)
    (ROOT/'GENERATION_BRANCH_AUDIT_20261103.json').write_text(json.dumps(report,ensure_ascii=False,indent=2),encoding='utf-8')
    print(json.dumps({k:v for k,v in report.items() if k!='rows'},ensure_ascii=False),flush=True)
if __name__=='__main__':main()
