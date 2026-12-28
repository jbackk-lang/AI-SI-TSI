"""Read-only measurement of decoder/source scale and teacher-forced accuracy."""
import io,json,sys
from pathlib import Path
import torch
ROOT=Path(__file__).parent
from context_span_reader_20261101 import load_student
from dialogue_generator_20261101 import pack,logits
from tsi_rebuild_20261028.snapshots import SnapshotQueue,_json

def main():
    torch.set_num_threads(1)
    base=ROOT/'tsi_rebuild_20261028/runs'
    parent=SnapshotQueue(base/'dialogue-lightning-pl-8m-20261101-5/snapshots').load()
    checkpoint=torch.load(io.BytesIO((base/'dialogue-foundation-joint-20261101-1/checkpoints/last.ckpt').read_bytes()),map_location='cpu',weights_only=False)
    model=load_student(parent).eval()
    model.load_state_dict({k.removeprefix('model.'):v for k,v in checkpoint['state_dict'].items()},strict=True)
    rows=[dict(source='U: '+n+' '+v+' '+o+'.\nCo robi '+n+'?\nA:',answer=n+' '+v+' '+o+'.')
          for n,v,o in [('Ola','czyta','list'),('Jan','niesie','plecak'),('Ewa','rysuje','koło'),('Adam','otwiera','okno')]]
    norms={}
    def decoder_hook(module,args):
        norms['decoder_input_norm']=float(args[0].norm(dim=-1).mean())
        norms['source_memory_norm']=float(args[1].norm(dim=-1).mean())
    handles=[model.decoder.register_forward_pre_hook(decoder_hook)]
    for i,layer in enumerate(model.decoder.layers):
        def hook(module,args,output,index=i):
            norms['cross_attention_'+str(index)+'_norm']=float(output[0].norm(dim=-1).mean())
        handles.append(layer.multihead_attn.register_forward_hook(hook))
    with torch.no_grad():
        s,p,t=pack(rows,'cpu');scores=logits(model,s,p);mask=t!=-100
        accuracy=float((scores.argmax(-1)[mask]==t[mask]).float().mean())
        correct=float(torch.nn.functional.cross_entropy(scores.transpose(1,2),t,ignore_index=-100))
        for h in handles:h.remove()
        wrong=float(torch.nn.functional.cross_entropy(logits(model,s.roll(1,0),p).transpose(1,2),t,ignore_index=-100))
    result=dict(updates=checkpoint['global_step'],norms=norms,teacher_forced_token_accuracy=accuracy,
                correct_source_nll=correct,wrong_source_nll=wrong,source_conditioning_gap=wrong-correct,weights_modified=False)
    _json(ROOT/'DIALOGUE_CONDITIONING_DIAGNOSIS_20261101.json',result)
    print(json.dumps(result),flush=True)

if __name__=='__main__':main()
