"""Check copy aggregation, source isolation, causality and exact reload parity."""
import copy
import json
from pathlib import Path
import torch
from evidence_generator import load_evidence_generator,batch_sources,answer_source

W=Path(__file__).resolve().parent
torch.set_num_threads(1)
model,tok=load_evidence_generator(W/'evidence-generator-20261026-v1/candidate.pt')
other,_=load_evidence_generator(W/'evidence-generator-20261026-v1/candidate.pt')
row=dict(context='Ewa ma zielony plecak. Adam ma czerwony plecak.',question='Jakiego koloru jest plecak Ewy?')
with torch.inference_mode():
    m,_=batch_sources(model,tok,[row]);m2,_=batch_sources(other,tok,[row])
    previous=torch.tensor([tok.token_to_id('[ASSISTANT]')])
    logp,_,_=model.step(previous,m['state'],m)
    logp2,_,_=other.step(previous,m2['state'],m2)
    assert torch.equal(logp,logp2),'Reload changed inference'
    assert abs(float(logp.exp().sum())-1)<1e-5,'Distribution lost normalization'
    # Every valid source token deliberately given one vocabulary address.
    # Duplicates must add probability, rather than overwrite one another.
    saved=copy.deepcopy(model.copy_gate.state_dict())
    model.copy_gate.weight.zero_();model.copy_gate.bias.fill_(100)
    synthetic={**m,'ids':torch.full_like(m['ids'],17)}
    copied,_,_=model.step(previous,m['state'],synthetic)
    assert float(copied.exp()[0,17])>0.99999,'Duplicate source positions lost copy mass'
    model.copy_gate.load_state_dict(saved)
    # The source encoder never sees response tokens. Altering a decoder input
    # can change response state but must leave its stored source untouched.
    before=m['h'].clone()
    model.step(torch.tensor([18]),m['state'],m)
    assert torch.equal(before,m['h']),'Decoder overwrote source memory'
    assert answer_source(model,tok,**row)==answer_source(other,tok,**row),'Greedy reload mismatch'
result=dict(reload_logits_identical=True,normalized_mixture=True,duplicate_copy_positions_aggregated=True,source_memory_immutable_during_decoding=True,greedy_reply_reload_identical=True)
(W/'evidence-generator-20261026-v1/runtime-checks.json').write_text(json.dumps(result,indent=2),encoding='utf-8')
print(json.dumps(result))
