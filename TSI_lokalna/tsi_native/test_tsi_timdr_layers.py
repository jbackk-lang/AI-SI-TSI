import json
from pathlib import Path
import torch
from tsi_clean_core import CleanTSI,encode,BOS,SEP

torch.set_num_threads(1);torch.manual_seed(271027)
m=CleanTSI(width=32,heads=4,encoder_layers=2,decoder_layers=2,max_context=128,timdr_encoder=True).eval()
assert m.source_position is None
src=torch.tensor([[BOS]+encode('LOGIC ternary BUF U')+[SEP]])
prefix=torch.tensor([[BOS]+encode('U')])
with torch.no_grad():
    baseline=m(src,prefix).clone()
    assert torch.isfinite(baseline).all()
    effects={}
    for name in ('signal','geometry','modal','chrono'):
        m.encoder.ablate=name
        effects[name]=float((m(src,prefix)-baseline).abs().max())
        assert effects[name]>1e-6,(name,effects)
    m.encoder.ablate=None
    changed=prefix.clone();changed[0,1]=encode('T')[0]
    assert torch.allclose(m(src,changed)[:,0],baseline[:,0],atol=1e-6)
    other=torch.tensor([[BOS]+encode('LOGIC ternary BUF F')+[SEP]])
    m(other,prefix)
    assert torch.allclose(m(src,prefix),baseline,atol=1e-6),'Cross-request state contamination'
    layer=m.encoder.layers[0]
    x=m.embedding(src);padding=src==0
    _,state=layer.self_attn(layer.norm1(x),padding)
    assert all(torch.isfinite(v).all() for group in (state.signal,state.geometry,state.modal,state.chrono) for v in group.values() if torch.is_tensor(v))
    assert torch.allclose(state.modal['truth_probabilities'].sum(-1),torch.ones_like(state.modal['possibility']),atol=1e-6)
    assert (state.signal['energy']>=0).all()
m.train();m.zero_grad(set_to_none=True)
logits=m(src,prefix);loss=logits.square().mean()+m.encoder.last_modal_logits.square().mean();loss.backward()
gradients={}
for name,fragment in [('signal','.phase.'),('geometry','.coordinates.'),('modal','.modal.'),('chrono','.history.')]:
    values=[p.grad for n,p in m.encoder.named_parameters() if fragment in n and p.grad is not None]
    assert values and all(torch.isfinite(v).all() for v in values),name
    gradients[name]=sum(float(v.abs().sum()) for v in values)
    assert gradients[name]>0,name
assert m.rules.verify() and m.rules.truth_tables.grad is None
report=dict(stream_ablation_logit_effects=effects,stream_gradient_sums=gradients,
    decoder_causality_verified=True,request_history_isolated=True,
    source_absolute_positions_removed=True,decoder_type='classical causal Transformer',
    rule_tables_unchanged=True,language_improvement_claimed=False)
Path('SPRAWDZIAN_TIMDR_RDZENIA_20261027.json').write_text(json.dumps(report,indent=2),encoding='utf-8')
print(json.dumps(report),flush=True)
