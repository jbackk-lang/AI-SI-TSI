import json,time
from pathlib import Path
import torch
from context_span_reader_20261101 import load_student
from diagnostic_dialogue_beam_20261101 import search
from tsi_rebuild_20261028.snapshots import SnapshotQueue,_json
ROOT=Path(__file__).parent

def main():
    torch.set_num_threads(2);base=ROOT/'tsi_rebuild_20261028/runs/dialogue-foundation-joint-20261101-6'
    snapshot=SnapshotQueue(base/'snapshots').load();model=load_student(snapshot).eval()
    greedy=json.loads((base/'assessment.json').read_text(encoding='utf-8'))['responses']
    rows=[]
    for case in greedy['outputs']:
        start=time.perf_counter();beam=search(model,case['source'])
        rows.append(dict(source=case['source'],expected=case['answer'],kind=case['kind'],greedy=case['text'],
            greedy_exact=case['exact'],beam=beam,beam_exact=beam['selected']['text']==case['answer'],seconds=round(time.perf_counter()-start,2)))
        print(json.dumps(dict(done=len(rows),greedy=case['text'],beam=beam['selected']['text']),ensure_ascii=False),flush=True)
    report=dict(step=snapshot['step'],greedy_exact=sum(r['greedy_exact'] for r in rows),beam_exact=sum(r['beam_exact'] for r in rows),total=len(rows),outputs=rows,
        weights_changed=False,reference_answers_sent_to_search=False,scope='same eight validation controls; inference change, not a training gain')
    _json(ROOT/'BEAM_FULL_CONTROLS_20261101.json',report)

if __name__=='__main__':main()
