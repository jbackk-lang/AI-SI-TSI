"""Verify the corrected teacher changes the actual gate gradient, no updates."""
import ast,json
from pathlib import Path
import torch
import train_dialogue_foundation_20261101 as f
from context_span_reader_20261101 import load_student
from tsi_rebuild_20261028.learning_head import head_run
from tsi_rebuild_20261028.snapshots import SnapshotQueue
ROOT=Path(__file__).parent
def main():
    torch.set_num_threads(1);run=head_run()
    model=load_student(SnapshotQueue(ROOT/'tsi_rebuild_20261028/runs'/run/'snapshots').load()).eval()
    f.GATE_SUPERVISION=True;f.REPLAY_THREE=False
    original=ast.parse((ROOT/'backups/before-copy-alignment-20261102/train_dialogue_foundation_20261101.py').read_text(encoding='utf-8'))
    function=next(n for n in original.body if isinstance(n,ast.FunctionDef) and n.name=='aligned_loss')
    namespace=dict(f.__dict__);exec(compile(ast.Module(body=[function],type_ignores=[]),'previous-alignment-teacher','exec'),namespace)
    row=dict(source='U: Ola czyta list, a Jan otwiera okno.\nCo robi Ola?\nA:',answer='Ola czyta list.')
    gradients={}
    for name,objective in [('previous',namespace['aligned_loss']),('corrected',f.aligned_loss)]:
        model.zero_grad(set_to_none=True);loss=objective(model,[row]);loss.backward()
        gradients[name]=dict(loss=float(loss.detach()),copy_gate_bias_gradient=float(model.dialogue_copy_gate.bias.grad.item()))
    report=dict(run=run,input=row['source'],target=row['answer'],gradients=gradients,optimizer_updates=0,
                reversed_gate_direction=gradients['previous']['copy_gate_bias_gradient']*gradients['corrected']['copy_gate_bias_gradient']<0)
    (ROOT/'COPY_TEACHER_GRADIENT_CHECK_20261102.json').write_text(json.dumps(report,ensure_ascii=False,indent=2),encoding='utf-8')
    print(json.dumps(report,ensure_ascii=False),flush=True)
if __name__=='__main__':main()
