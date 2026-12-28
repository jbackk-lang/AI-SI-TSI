"""Check that another batch member/padding cannot alter a prompt's meaning."""
import json
from pathlib import Path
import torch
from train_dictionary_semantics_20261102 import known_intents
from dialogue_generator_20261101 import pack,encode_dialogue,generate
from context_span_reader_20261101 import load_student
from tsi_rebuild_20261028.learning_head import head_run
from tsi_rebuild_20261028.snapshots import SnapshotQueue
ROOT=Path(__file__).parent
def main():
    torch.set_num_threads(1);run=head_run()
    model=load_student(SnapshotQueue(ROOT/'tsi_rebuild_20261028/runs'/run/'snapshots').load()).eval()
    cases=known_intents();single,_,_=pack(cases[:1],'cpu');batch,_,_=pack(cases,'cpu')
    with torch.no_grad():
        a=encode_dialogue(model,single)[0]
        b=encode_dialogue(model,batch)[0][:1,:single.shape[1]]
    difference=float((a-b).abs().max())
    alone=generate(model,[r['source'] for r in cases[:1]],max_tokens=112)[0]
    together=generate(model,[r['source'] for r in cases],max_tokens=112)[0]
    report=dict(run=run,hidden_max_difference=difference,same_response=alone['text']==together['text'],
        single=alone['text'],batch=together['text'],passed=difference<1e-4 and alone['text']==together['text'])
    (ROOT/'DIALOGUE_BATCH_INVARIANCE_20261102.json').write_text(json.dumps(report,ensure_ascii=False,indent=2),encoding='utf-8')
    print(json.dumps(report,ensure_ascii=False),flush=True)
if __name__=='__main__':main()
