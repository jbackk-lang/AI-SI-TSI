import json,math
from pathlib import Path
import torch
from context_span_reader_20261101 import load_student,read_source
from dialogue_generator_20261101 import logits,pack,encode_dialogue
from dialogue_pointer_20261101 import PointerDecoderCache,readout
from tsi_rebuild_20261028.snapshots import SnapshotQueue,_json
from tsi_rebuild_20261028.learning_head import head_run

ROOT=Path(__file__).parent

def main():
    torch.set_num_threads(1)
    snapshot=SnapshotQueue(ROOT/'tsi_rebuild_20261028/runs'/head_run()/'snapshots').load()
    model=load_student(snapshot,upgrade_dialogue_pointer=True).eval()
    shared={**snapshot['weights'],**snapshot['context_reader_weights']}
    assert all(torch.equal(v,model.state_dict()[k]) for k,v in shared.items())
    rows=[dict(source='U: Ola czyta list.\nCo robi Ola?\nA:',answer='Ola czyta list.')]
    source,prefix,target=pack(rows,'cpu')
    with torch.no_grad():
        full=logits(model,source,prefix)
        memory,padding=encode_dialogue(model,source);cache=PointerDecoderCache(model,memory,padding)
        incremental=[]
        for j in range(prefix.shape[1]):
            hidden=cache.step(prefix[:,j:j+1],j)
            incremental.append(readout(model,hidden,source,cache.last_cross_attention))
        incremental=torch.cat(incremental,1)
        difference=float((full-incremental).abs().max())
        same=bool(torch.equal(full.argmax(-1),incremental.argmax(-1)))
        normalized=bool(torch.allclose(full.exp().sum(-1),torch.ones_like(full[...,0]),atol=1e-5))
        retained=read_source(model,'Jaka jest objętość?','Objętość: 3 l. Gotowanie: 75 min.')
    result=dict(cache_max_log_probability_difference=difference,argmax_identical=same,probabilities_normalized=normalized,
        retained_reader_answer=retained.get('text'),old_weights_identical=True,output_plan_supplied=False)
    _json(ROOT/'DIALOGUE_POINTER_TECHNICAL_CHECK_20261101.json',result)
    print(json.dumps(result))
    assert difference<1e-4 and same and normalized and retained.get('text')=='3 l'

if __name__=='__main__':main()
