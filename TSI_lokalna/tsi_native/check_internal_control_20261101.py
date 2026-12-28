"""Read-only test: does an internal signal actually inspect the answer?

References label diagnostic pairs; they are not used to replace generation.
Token confidence is measured under a supplied candidate prefix, not treated
as an independent correctness verdict.
"""
import json
from pathlib import Path
import torch
from context_span_reader_20261101 import load_student
from dialogue_generator_20261101 import pack,logits
from tsi_rebuild_20261028.snapshots import SnapshotQueue,_json

ROOT=Path(__file__).parent
CASES=[
    ('name','U: Jak się nazywasz?\nA:',
     'Cześć! Nazywam się TSI.','Poznaj jego znaczenie i użyj go w kilku zdaniach.'),
    ('source_role','U: Ola czyta list.\nCo robi Ola?\nA:',
     'Ola czyta list.','Adam otwiera okno.'),
    ('new_word','U: Iga ogląda mapę.\nCo robi Iga?\nA:',
     'Iga ogląda mapę.','Iga oglda odlda oda odlda oda odlda odaę.'),
]

def inspect(model,source,answer):
    s,p,t=pack([dict(source=source,answer=answer)],'cpu')
    logprob=logits(model,s,p).log_softmax(-1)
    valid=t!=-100
    selected=logprob.gather(-1,t.clamp_min(0)[...,None]).squeeze(-1)[valid]
    modal=model.timdr.last_modal_logits.detach().clone()
    return dict(mean_candidate_nll=float(-selected.mean()),
                candidate_probability_geometric_mean=float(selected.mean().exp()),
                first_byte_probability=float(selected[0].exp()),
                input_modal_components=modal.softmax(-1)[0].tolist(),
                _modal_tensor=modal)

def main():
    torch.set_num_threads(1);base=ROOT/'tsi_rebuild_20261028/runs'
    outputs=[]
    for run in ('dialogue-foundation-joint-20261101-5','dialogue-foundation-joint-20261101-6'):
        snapshot=SnapshotQueue(base/run/'snapshots').load()
        model=load_student(snapshot).eval();rows=[]
        with torch.no_grad():
            for name,source,correct,wrong in CASES:
                a=inspect(model,source,correct);b=inspect(model,source,wrong)
                same=torch.equal(a.pop('_modal_tensor'),b.pop('_modal_tensor'))
                rows.append(dict(case=name,source=source,correct_candidate=correct,wrong_candidate=wrong,
                    correct_measurement=a,wrong_measurement=b,
                    modal_identical_for_correct_and_wrong_answer=bool(same),
                    correct_candidate_preferred=a['mean_candidate_nll']<b['mean_candidate_nll'],
                    internal_answer_verdict=None))
        report=dict(run=run,step=snapshot['step'],cases=rows)
        outputs.append(report)
        print(json.dumps(report,ensure_ascii=False),flush=True)
        del model
    _json(ROOT/'INTERNAL_CONTROL_CHECK_20261101.json',dict(models=outputs,weights_changed=False,
        modal_scope='input encoder state; generated answer is not fed into this signal',
        decoder_probability_scope='candidate likelihood, not verified semantic correctness',
        structural_findings=['raw generator has no answer re-reading step',
            'formal rule buffer verification is external to free-response correctness',
            'no internal accept/reject gate based on answer/source consistency']))

if __name__=='__main__':main()
