"""Read-only capacity/finite-state audit; never updates model or optimizer."""
import json
from pathlib import Path
import torch
from tsi_rebuild_20261028.learning_head import head_run
from tsi_rebuild_20261028.snapshots import SnapshotQueue
from context_span_reader_20261101 import load_student
from dialogue_generator_20261101 import pack, encode_dialogue

ROOT=Path(__file__).resolve().parent

def main():
    torch.set_num_threads(1)
    run=head_run(); folder=ROOT/'tsi_rebuild_20261028/runs'/run
    payload=SnapshotQueue(folder/'snapshots').load()
    model=load_student(payload).eval()
    assessment=json.loads((folder/'assessment.json').read_text(encoding='utf-8'))
    rows=[]
    for group in ('after','after_known_intents','after_unseen'):
        for row in assessment[group]['outputs']:
            expected=row['answer']; text=row['text']
            rows.append(dict(group=group,source=row['source'],answer=text,exact=row['exact'],
                input_bytes_with_markers=len(row['source'].encode('utf-8'))+2,
                expected_bytes=len(expected.encode('utf-8')),
                emitted_tokens=row['emitted_tokens'],termination=row['termination'],utf8_valid=row['utf8_valid']))
    finite=all(bool(torch.isfinite(p).all()) for p in model.parameters())
    sources=[dict(source=row['source'],answer='') for row in rows[:3]]
    source,_,_=pack(sources,'cpu')
    with torch.no_grad():
        first,_=encode_dialogue(model,source)
        # An unrelated call must not leave persistent state in this path.
        other,_,_=pack([dict(source='U: Inne pytanie.\nA:',answer='')],'cpu')
        encode_dialogue(model,other)
        repeated,_=encode_dialogue(model,source)
    report=dict(run=run,step=payload['step'],max_context=model.config['max_context'],
        parameters_finite=finite,encoder_activations_finite=bool(torch.isfinite(first).all()),
        repeated_after_other_input_max_difference=float((first-repeated).abs().max()),
        evaluation_output_budget=112,
        inputs_exceeding_context=sum(r['input_bytes_with_markers']>model.config['max_context'] for r in rows),
        references_exceeding_output_budget=sum(r['expected_bytes']+1>112 for r in rows),
        wrong_answers_ending_before_budget=sum(not r['exact'] and r['termination']=='model_eos' and r['emitted_tokens']<112 for r in rows),
        wrong_answers_reaching_budget=sum(not r['exact'] and r['termination']=='token_budget' for r in rows),
        rows=rows,weights_updated=False,
        scope='Finite parameters, input/output limits and inference state. Does not rule out representational saturation or training interference.')
    (ROOT/'CAPACITY_AUDIT_20261103.json').write_text(json.dumps(report,ensure_ascii=False,indent=2),encoding='utf-8')
    print(json.dumps({k:v for k,v in report.items() if k!='rows'},ensure_ascii=False),flush=True)

if __name__=='__main__':main()
