"""Excitation reversibility and absence of parameter mutation at inference."""
import hashlib,json
from pathlib import Path
import torch
from evidence_generator import load_evidence_generator,batch_sources
W=Path(__file__).resolve().parent;R=W/'rhythm-search-20261026-v1'
torch.set_num_threads(1)
model,tok=load_evidence_generator(R/'parent.pt');model.eval()
def digest():
    sha=hashlib.sha256()
    for name,value in model.state_dict().items():
        sha.update(name.encode());sha.update(value.detach().contiguous().cpu().numpy().tobytes())
    return sha.hexdigest()
before=digest()
with torch.inference_mode():
    memory,_=batch_sources(model,tok,[dict(context='Ola ma zielony plecak. Jan ma czerwony plecak.',question='Jakiego koloru jest plecak Oli?')])
    previous=torch.tensor([tok.token_to_id('[ASSISTANT]')])
    model.encoder_excitation=0.0
    base,_,_=model.step(previous,memory['state'],memory)
    model.encoder_excitation=0.002
    perturbed,_,_=model.step(previous,memory['state'],memory)
    model.encoder_excitation=0.0
    restored,_,_=model.step(previous,memory['state'],memory)
    difference=float((perturbed-base).abs().max())
    assert difference>0 and torch.equal(base,restored)
assert before==digest()
assert model.verify_logic()
result=dict(excitation_changes_output=difference,turning_off_restores_identical_logits=True,
            parameter_bytes_unchanged=True,frozen_logic_unchanged=True,main_training_modified=False)
(R/'excitation-preflight.json').write_text(json.dumps(result,indent=2),encoding='utf-8')
print(json.dumps(result))
