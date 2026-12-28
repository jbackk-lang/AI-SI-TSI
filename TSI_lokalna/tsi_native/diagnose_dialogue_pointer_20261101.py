import io,json
from pathlib import Path
import torch
from context_span_reader_20261101 import load_student
from dialogue_generator_20261101 import logits,pack
from tsi_rebuild_20261028.snapshots import SnapshotQueue,_json
ROOT=Path(__file__).parent

def main():
    torch.set_num_threads(1);base=ROOT/'tsi_rebuild_20261028/runs'
    parent=SnapshotQueue(base/'dialogue-foundation-joint-20261101-2/snapshots').load()
    model=load_student(parent,upgrade_dialogue_pointer=True).eval()
    checkpoint=torch.load(io.BytesIO((base/'dialogue-foundation-joint-20261101-3/checkpoints/last.ckpt').read_bytes()),map_location='cpu',weights_only=False)
    model.load_state_dict({k.removeprefix('model.'):v for k,v in checkpoint['state_dict'].items()})
    rows=[dict(source='U: '+n+' '+v+' '+o+'.\nCo robi '+n+'?\nA:',answer=n+' '+v+' '+o+'.')
          for n,v,o in [('Ola','czyta','list'),('Jan','niesie','plecak'),('Ewa','rysuje','koło'),('Adam','otwiera','okno')]]
    attention=[];gates=[]
    hooks=[model.dialogue_copy_gate.register_forward_hook(lambda m,a,o:gates.append(o)),
           model.decoder.layers[-1].multihead_attn.register_forward_hook(lambda m,a,o:attention.append(o[1]))]
    with torch.no_grad():
        s,p,t=pack(rows,'cpu');out=logits(model,s,p);mask=(t!=-100)&(t!=2)
        copied=s.gather(1,attention[0].mean(1).argmax(-1))
        result=dict(updates=checkpoint['global_step'],teacher_forced_accuracy=float((out.argmax(-1)[mask]==t[mask]).float().mean()),
            copied_byte_accuracy=float((copied[mask]==t[mask]).float().mean()),mean_copy_gate=float(gates[0].sigmoid().squeeze(-1)[mask].mean()),
            mean_eos_copy_gate=float(gates[0].sigmoid().squeeze(-1)[t==2].mean()))
    for h in hooks:h.remove()
    _json(ROOT/'DIALOGUE_POINTER_DIAGNOSIS_20261101.json',result);print(json.dumps(result))

if __name__=='__main__':main()
