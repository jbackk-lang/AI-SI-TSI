"""Same weights, source prompts and decoder; only definition input is ablated."""
import json
from pathlib import Path
import torch
from train_intent_contrast_20261102 import assess,protected,unseen
from train_dictionary_semantics_20261102 import known_intents
from context_span_reader_20261101 import load_student
from tsi_rebuild_20261028.learning_head import head_run
from tsi_rebuild_20261028.snapshots import SnapshotQueue
ROOT=Path(__file__).parent
def main():
    torch.set_num_threads(2);run=head_run()
    model=load_student(SnapshotQueue(ROOT/'tsi_rebuild_20261028/runs'/run/'snapshots').load()).eval()
    cases=known_intents()+unseen()+protected()
    active=assess(model,cases)
    weight=model.context_reader['semantic'].weight
    saved=weight.detach().clone()
    try:
        with torch.no_grad():weight.zero_()
        ablated=assess(model,cases)
    finally:
        with torch.no_grad():weight.copy_(saved)
    rows=[]
    for i,(a,b) in enumerate(zip(active['outputs'],ablated['outputs'])):
        rows.append(dict(group='known' if i<8 else 'unseen' if i<12 else 'protected',question=a['source'],expected=a['answer'],
                         with_definitions=a['text'],without_definitions=b['text'],with_correct=a['exact'],without_correct=b['exact']))
    groups={group:dict(with_definitions=sum(r['with_correct'] for r in rows if r['group']==group),without_definitions=sum(r['without_correct'] for r in rows if r['group']==group),total=sum(r['group']==group for r in rows)) for group in ('known','unseen','protected')}
    report=dict(run=run,groups=groups,rows=rows,checkpoint_modified=False,optimizer_updates=0)
    (ROOT/('SEMANTIC_OUTPUT_ABLATION_'+run+'.json')).write_text(json.dumps(report,ensure_ascii=False,indent=2),encoding='utf-8')
    print(json.dumps(dict(run=run,groups=groups),ensure_ascii=False),flush=True)
if __name__=='__main__':main()
