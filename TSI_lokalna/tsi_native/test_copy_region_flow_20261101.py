"""Read-only copy-region ablation for the declared elementary dialogue wire.

Only input structure is used. References never enter the decoder or mask.
This parser is experimental, not a universal free-language request reader.
"""
from pathlib import Path
from unittest.mock import patch
import json,time
import torch
import dialogue_pointer_20261101 as pointer
from dialogue_generator_20261101 import generate
from context_span_reader_20261101 import load_student
from tsi_rebuild_20261028.snapshots import SnapshotQueue,_json
from tsi_rebuild_20261028.learning_head import head_run
ROOT=Path(__file__).parent

def source_mask(source):
    mask=torch.zeros_like(source,dtype=torch.bool)
    for i,row in enumerate(source.detach().cpu().tolist()):
        text=bytes(x-4 for x in row if x>=4).decode('utf-8')
        if not text.startswith('U: ') or not text.endswith('\nA:'):continue
        end=len(text)-3;start=3
        payload=text[start:end]
        if payload.startswith('Powtórz: '):start+=len('Powtórz: ')
        elif '\n' in payload:end=text.rfind('\n',start,end)
        else:continue
        begin=1+len(text[:start].encode());stop=1+len(text[:end].encode())
        mask[i,begin:stop]=True
    return mask

def make_readout():
    cache=[]
    def readout(model,hidden,source,attention):
        if not cache or cache[0] is not source:cache[:]=[source,source_mask(source)]
        allowed=cache[1];probability=model.dialogue_output(hidden).softmax(-1)
        weights=attention.mean(1).masked_fill(~allowed[:,None,:],0.)
        weights=weights/weights.sum(-1,keepdim=True).clamp_min(1e-9)
        copied=torch.zeros_like(probability)
        copied.scatter_add_(2,source[:,None,:].expand(-1,hidden.shape[1],-1),weights)
        gate=model.dialogue_copy_gate(hidden).sigmoid()*allowed.any(1)[:,None,None]
        return (gate*copied+(1-gate)*probability).clamp_min(1e-12).log()
    return readout

def main():
    torch.set_num_threads(2);run=head_run();base=ROOT/'tsi_rebuild_20261028/runs'/run
    snapshot=SnapshotQueue(base/'snapshots').load();model=load_student(snapshot).eval()
    cases=json.loads((base/'assessment.json').read_text(encoding='utf-8'))['responses']['outputs']
    outputs=[]
    for row in cases:
        with patch.object(pointer,'readout',make_readout()):
            result=generate(model,[row['source']],112)[0]
        outputs.append(dict(source=row['source'],reference=row['answer'],before=row['text'],before_exact=row['exact'],
            after=result,after_exact=result['text']==row['answer']))
        print(json.dumps(dict(source=row['source'],after=result['text']),ensure_ascii=False),flush=True)
    unchanged=all(torch.equal(v,model.state_dict()[k]) for k,v in {**snapshot['weights'],**snapshot['context_reader_weights']}.items())
    assert unchanged
    _json(ROOT/'COPY_REGION_FLOW_CHECK_20261101.json',dict(run=run,step=snapshot['step'],
        before_exact=sum(r['before_exact'] for r in outputs),after_exact=sum(r['after_exact'] for r in outputs),
        total=len(outputs),outputs=outputs,weights_changed=False,references_supplied_to_generation=False,
        production_changed=False))

if __name__=='__main__':main()
