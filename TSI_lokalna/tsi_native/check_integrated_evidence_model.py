"""Whole-model gradients, real updates, neutral coupling and save/load parity."""
import copy,json
from pathlib import Path
import torch
from evidence_generator import load_evidence_generator,batch_sources
from integrated_evidence_model import initialize_integrated,integrated_payload
from span_reader_curriculum import build

W=Path(__file__).resolve().parent;R=W/'integrated-evidence-20261026-v1';R.mkdir(exist_ok=True)
torch.set_num_threads(1);torch.manual_seed(261075)
seed=W/'evidence-logic-20261026-v3/latest-training.pt'
cp=torch.load(seed,map_location='cpu',weights_only=True)
original,tok=load_evidence_generator(seed)
model,_,meta=initialize_integrated(seed);model.eval();original.eval()
row=next(r for r in build()['train'] if not r['missing'])
with torch.no_grad():
    m,_=batch_sources(model,tok,[row]);base,_=batch_sources(original,tok,[row])
    previous=torch.tensor([tok.token_to_id('[ASSISTANT]')])
    gate=model.encoder_gate.clone();model.encoder_gate.zero_()
    z,_,_=model.step(previous,m['state'],m);reference,_,_=original.step(previous,base['state'],base)
    neutral_difference=float((z-reference).abs().max());assert neutral_difference==0
    model.encoder_gate.copy_(gate)
    live,_,_=model.step(previous,m['state'],m)
    coupling_difference=float((live-reference).abs().max());assert coupling_difference>0
    # Both encoder halves affect the very same output stream.
    half=int((~m['encoder_padding'][0]).sum())//2
    influence=[]
    for i in range(2):
        altered={**m,'encoder_memory':m['encoder_memory'].clone()};altered['encoder_memory'][:,i*half:(i+1)*half]=0
        zz,_,_=model.step(previous,m['state'],altered);influence.append(float((zz-live).abs().max()))
    assert all(v>0 for v in influence)
before={k:v.detach().clone() for k,v in model.state_dict().items()}
model.train();memory,_=batch_sources(model,tok,[row])
gold=torch.tensor([tok.encode(row['answer']).ids+[tok.token_to_id('[EOS]')]])
loss=model.teacher_force(memory,gold,tok.token_to_id('[ASSISTANT]'));loss.backward()
def gradient(prefix):
    return sum(float(p.grad.abs().sum()) for name,p in model.named_parameters() if name.startswith(prefix) and p.grad is not None)
prefixes=['reader.backbone.','cell.','encoder_attention.','encoders.cores.0.','encoders.cores.1.',
 'encoders.cores.0.retained.language.expansion_context.','encoders.cores.1.retained.language.expansion_context.']
gradients={p:gradient(p) for p in prefixes};assert all(v>0 for v in gradients.values()),gradients
optimizer=torch.optim.AdamW([p for p in model.parameters() if p.requires_grad],lr=1e-6)
optimizer.step();model.verify_logic()
changes={prefix:sum(not torch.equal(value,before[name]) for name,value in model.state_dict().items() if name.startswith(prefix)) for prefix in prefixes}
assert all(v>0 for v in changes.values()),changes
# This is a training-row update test, not an extra lesson or selected candidate.
# Restore the exact integration seed, including both original encoders.
model.load_state_dict(before);model.zero_grad(set_to_none=True);model.eval();model.verify_logic()
payload=integrated_payload(model,cp['reader_config'],meta,cp['step'],integration_seed=True,parent_evidence_checkpoint=str(seed.relative_to(W)))
torch.save(payload,R/'seed.pt')
restored,_=load_evidence_generator(R/'seed.pt')
with torch.no_grad():
    mm,_=batch_sources(restored,tok,[row]);zz,_,_=restored.step(previous,mm['state'],mm)
    current,_=batch_sources(model,tok,[row]);expected,_,_=model.step(previous,current['state'],current)
    reload_difference=float((zz-expected).abs().max());assert reload_difference==0
report=dict(integrated=True,source_step=cp['step'],zero_coupling_logit_difference=neutral_difference,
 coupling_logit_difference=coupling_difference,both_encoder_output_influences=influence,
 gradient_l1=gradients,changed_tensors_after_real_optimizer_step=changes,
 test_update_reverted_before_seed_save=True,frozen_logic_count=len(model.logic_guard.reference),
 frozen_logic_unchanged=True,reload_logit_difference=reload_difference,
 parameters=sum(p.numel() for p in model.parameters()),single_checkpoint=True,production_changed=False)
(R/'integration-check.json').write_text(json.dumps(report,indent=2),encoding='utf-8')
print(json.dumps(report),flush=True)
