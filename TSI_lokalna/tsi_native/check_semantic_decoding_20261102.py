"""Compare free sequence search with greedy output on the same new weights."""
import json,time
from pathlib import Path
import torch
from context_span_reader_20261101 import load_student
from diagnostic_dialogue_beam_20261101 import search
from train_intent_contrast_20261102 import protected,unseen,assess
from tsi_rebuild_20261028.learning_head import head_run
from tsi_rebuild_20261028.snapshots import SnapshotQueue
ROOT=Path(__file__).parent
def main():
    torch.set_num_threads(2);run=head_run()
    if not run.startswith('dictionary-semantics-joint-'):raise RuntimeError('Semantic training has not published its complete checkpoint')
    model=load_student(SnapshotQueue(ROOT/'tsi_rebuild_20261028/runs'/run/'snapshots').load()).eval()
    cases=protected()+unseen();greedy=assess(model,cases);rows=[]
    report_path=ROOT/('SEMANTIC_DECODING_'+run+'.json')
    for i,(case,old) in enumerate(zip(cases,greedy['outputs'])):
        start=time.perf_counter();result=search(model,case['source'],beams=6,max_tokens=112)
        selected=result['selected']
        row=dict(question=case['source'],expected=case['answer'],group='protected' if i<7 else 'unseen',
                 greedy=old['text'],greedy_exact=old['exact'],beam=selected['text'],beam_exact=selected['text']==case['answer'],
                 seconds=round(time.perf_counter()-start,3),utf8_valid=selected['utf8_valid'],termination=selected['termination'],
                 search_received_reference=result['reference_answer_received'])
        rows.append(row)
        report=dict(run=run,greedy=sum(r['greedy_exact'] for r in rows),beam=sum(r['beam_exact'] for r in rows),total=len(rows),rows=rows,weights_changed=False)
        report_path.write_text(json.dumps(report,ensure_ascii=False,indent=2),encoding='utf-8')
        print(json.dumps(row,ensure_ascii=False),flush=True)
if __name__=='__main__':main()
