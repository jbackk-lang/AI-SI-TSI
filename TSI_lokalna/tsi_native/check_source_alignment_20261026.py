"""Check source spans, padding and real encoder/attention gradients before use."""
import json,torch
from pathlib import Path
from entry_memory_runtime import restore_entry_runtime
from entry_joint_batch_20261026 import EntryJointBatch
from logic_weight_guard import LogicWeightGuard
W=Path(__file__).resolve().parent;R=W/'source-alignment-preflight-20261026-v1';R.mkdir(exist_ok=True);torch.set_num_threads(2)
rt,guard=restore_entry_runtime(torch.load(W/'joint-dialogue-training-20261026-language-v4/candidate.pt',map_location='cpu',weights_only=True));rt.encoders.eval().requires_grad_(True);rt.encoders.joint_gradients=True;rt.encoders.coupling_enabled=False;guard=LogicWeightGuard(rt.encoders);rt.decoder.eval().requires_grad_(True)
data=json.loads((W/'joint-dialogue-training-20261026-grounded-v5/data.json').read_text(encoding='utf-8'));rows=[next(r for r in data['train'] if r['topic']==t) for t in ('source_definition','source_example','conversation_opening')]
batch=EntryJointBatch(rt);rt.decoder.capture_cross_attention=True;out=batch.forward(rows);loss,count=batch.alignment_loss(rows);assert count>0 and torch.isfinite(loss);loss.backward()
def norm(module):return sum(float(p.grad.square().sum()) for p in module.parameters() if p.grad is not None)**.5
result=dict(aligned_tokens=count,alignment_loss=float(loss.detach()),encoder0_gradient=norm(rt.encoders.cores[0]),encoder1_gradient=norm(rt.encoders.cores[1]),last_attention_gradient=norm(rt.decoder.cross_attention[-1]),mixed_row_lengths=[len(batch.encoded(r)[0]) for r in rows],rule_matrices_unchanged=guard.verify(),inference_answer_constraints_added=False,optimizer_updates=0)
assert result['encoder0_gradient']>0 and result['encoder1_gradient']>0 and result['last_attention_gradient']>0
(R/'result.json').write_text(json.dumps(result,indent=2),encoding='utf-8');print(json.dumps(result),flush=True)
