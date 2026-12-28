"""Compare complete-prefix and cached decoding; no semantic answer oracle."""
import json
from pathlib import Path
import torch
from tsi_rebuild_20261028.learning_head import head_run
from tsi_rebuild_20261028.snapshots import SnapshotQueue
from context_span_reader_20261101 import load_student
from dialogue_generator_20261101 import pack,logits,encode_dialogue
from dialogue_pointer_20261101 import PointerDecoderCache,readout
from tsi_rebuild_20261028.core import BOS,encode
ROOT=Path(__file__).parent
def main():
    torch.set_num_threads(1)
    run=head_run();snapshot=SnapshotQueue(ROOT/'tsi_rebuild_20261028/runs'/run/'snapshots').load()
    model=load_student(snapshot).eval();rows=[]
    for text,prefix in [('U: Iga ogląda mapę.\nCo robi Iga?\nA:','Iga ogląda'),('U: Emma opens the window.\nWhat is Emma doing?\nA:','Emma opens')]:
        s,p,_=pack([dict(source=text,answer=prefix)],'cpu')
        with torch.no_grad():
            full=logits(model,s,p)
            memory,padding=encode_dialogue(model,s);cache=PointerDecoderCache(model,memory,padding)
            outputs=[]
            for i in range(p.shape[1]):
                hidden=cache.step(p[:,i:i+1],i)
                outputs.append(readout(model,hidden,s,cache.last_cross_attention))
            incremental=torch.cat(outputs,1)
        difference=float((full-incremental).abs().max())
        rows.append(dict(input=text,max_log_probability_difference=difference,
            same_greedy_tokens=bool(torch.equal(full.argmax(-1),incremental.argmax(-1))),passed=difference<1e-3))
    report=dict(run=run,rows=rows,passed=all(r['passed'] for r in rows))
    (ROOT/'DIALOGUE_DECODE_PARITY_20261102.json').write_text(json.dumps(report,ensure_ascii=False,indent=2),encoding='utf-8')
    print(json.dumps(report,ensure_ascii=False),flush=True)
    assert report['passed']
if __name__=='__main__':main()
