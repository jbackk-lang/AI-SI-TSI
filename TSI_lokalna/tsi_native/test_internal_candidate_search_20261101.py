import json,time
from pathlib import Path
import torch
from context_span_reader_20261101 import load_student
from dialogue_generator_20261101 import generate
from diagnostic_dialogue_beam_20261101 import search
from tsi_rebuild_20261028.snapshots import SnapshotQueue,_json
ROOT=Path(__file__).parent

def main():
    torch.set_num_threads(2)
    snapshot=SnapshotQueue(ROOT/'tsi_rebuild_20261028/runs/dialogue-foundation-joint-20261101-6/snapshots').load()
    model=load_student(snapshot).eval();rows=[]
    for source in ('U: Jak się nazywasz?\nA:',
                   'U: Ola czyta list.\nCo robi Ola?\nA:',
                   'U: Iga ogląda mapę.\nCo robi Iga?\nA:'):
        started=time.perf_counter();greedy=generate(model,[source],max_tokens=112)[0]
        beam=search(model,source)
        row=dict(source=source,greedy=greedy,beam=beam,seconds=round(time.perf_counter()-started,2))
        rows.append(row);print(json.dumps(row,ensure_ascii=False),flush=True)
    unchanged=all(torch.equal(value,model.state_dict()[key]) for key,value in {**snapshot['weights'],**snapshot['context_reader_weights']}.items())
    assert unchanged
    _json(ROOT/'INTERNAL_CANDIDATE_SEARCH_20261101.json',dict(step=snapshot['step'],outputs=rows,weights_unchanged=True,
        scope='inference search ablation, not a new training method or a semantic self-verifier'))

if __name__=='__main__':main()
