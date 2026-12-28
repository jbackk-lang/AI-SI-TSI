"""Controlled alternative: same parent and context data, all decoder layers."""
from pathlib import Path
import json
W=Path(__file__).resolve().parent
source=(W/'train_language_foundation_20261024.py').read_text(encoding='utf-8')
source=source.replace("assert parent.get('qualified_on_protected_48'),'Start from a candidate retaining all old answers'", "assert parent.get('qualified_on_protected_48'),'Start from a candidate retaining all old answers'\nassert parent['sha256']=='baabdd5324127688377dfa17e03a5548ff3f9b27c4ffc110296b651cc283747b','Use the same parent for comparison'")
source=source.replace("p.requires_grad_(extra or name in ('cross_gate','output.weight'))","p.requires_grad_(True)")
source=source.replace('mask=torch.zeros_like(decoder.cross_gate);mask[4:]=1','mask=torch.ones_like(decoder.cross_gate)*.05;mask[4:]=1')
source=source.replace('assert torch.equal(decoder.cross_gate[:4].detach(),old_gates)','assert torch.isfinite(decoder.cross_gate).all()')
source=source.replace('input_embedding_frozen=True','input_embedding_frozen=False')
source=source.replace("trainable='Output matrix, added decoder layers 4..11 and their cross-attention gates'", "trainable='Entire native decoder; original layers, input embedding, positions and normalization use lower learning rate'")
source=source.replace("frozen='Both encoders and logical matrices, original decoder layers 0..3, input embedding, positions, old cross gates and final normalization'", "frozen='Both source encoders and their logical/schema matrices'")
start=source.index("extra=[p for name,p in decoder.named_parameters()")
end=source.index('new_runtime=DirectDecoderRuntime',start)
optimizer='''slow=[];fast=[]
for name,p in decoder.named_parameters():
    if name=='output.weight':continue
    original_layer=name.startswith(('blocks.','cross_attention.','cross_norm.')) and int(name.split('.')[1])<4
    (slow if original_layer or name.startswith(('embedding.','position.','norm.')) else fast).append(p)
optimizer=torch.optim.AdamW([dict(params=slow,lr=.000005),dict(params=fast,lr=.0002),dict(params=[decoder.output.weight],lr=.0005)],weight_decay=0)
'''
source=source[:start]+optimizer+source[end:]
source=source.replace("correction=torch.optim.AdamW([p for p in decoder.parameters() if p.requires_grad],lr=.00003,weight_decay=0)","correction=torch.optim.AdamW([dict(params=slow,lr=.000002),dict(params=fast,lr=.00003),dict(params=[decoder.output.weight],lr=.00003)],weight_decay=0)")
assert 'p.requires_grad_(True)' in source and 'params=slow,lr=.000005' in source
compile(source,'train_full_generator_context_20261024.py','exec')
target=W/'train_full_generator_context_20261024.py'
if target.exists():assert target.read_text(encoding='utf-8')==source
else:target.write_text(source,encoding='utf-8')
spec=dict(parent_sha256='baabdd5324127688377dfa17e03a5548ff3f9b27c4ffc110296b651cc283747b',
    data='Same 56 two-turn teaching combinations and eight held-out combinations',
    decision_basis='Training-context accuracy 2/56 initially, 7/56 after updates 10 and 20; no held-out responses inspected for this alternative',
    original_decoder_lr=.000005,added_layers_lr=.0002,output_lr=.0005,
    source_encoders_frozen=True,logical_matrices_frozen=True,protected_examples=56,application_deployment=False)
(W/'language-foundation-20261024-v1/full-generator-comparison-plan.json').write_text(json.dumps(spec,indent=2),encoding='utf-8')
print(json.dumps(spec))
