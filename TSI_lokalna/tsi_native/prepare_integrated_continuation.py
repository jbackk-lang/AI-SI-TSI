"""Package working/accepted weights and carry named optimizer history forward."""
import copy,json
from pathlib import Path
import torch
from evidence_generator import load_evidence_generator
W=Path(__file__).resolve().parent;R=W/'integrated-evidence-20261026-v1'
torch.set_num_threads(1)
payload=torch.load(R/'seed.pt',map_location='cpu',weights_only=True)
working=torch.load(W/'evidence-logic-20261026-v3/latest-training.pt',map_location='cpu',weights_only=True)
assert payload['step']==working['step'],'Integration seed must match the saved working state'
old,_=load_evidence_generator(W/'evidence-logic-20261026-v3/latest-training.pt')
names=[[n for n,p in old.named_parameters() if not n.startswith('reader.')],[n for n,p in old.named_parameters() if n.startswith('reader.')]]
assert all(len(a)==len(b['params']) for a,b in zip(names,working['optimizer']['param_groups']))
payload.update(legacy_optimizer=working['optimizer'],legacy_optimizer_names=names)
for key in ('queue','seen_ids','python_rng','torch_rng'):
    if key in working:payload[key]=working[key]
torch.save(payload,R/'working-seed.pt')
accepted=torch.load(W/'evidence-logic-20261026-v3/candidate.pt',map_location='cpu',weights_only=True)
accepted_payload={k:v for k,v in payload.items() if k not in ('legacy_optimizer','legacy_optimizer_names','queue','seen_ids','python_rng','torch_rng')}
accepted_weights=dict(payload['weights'])
accepted_weights.update(accepted['weights'])
accepted_payload.update(weights=accepted_weights,step=accepted['step'],integration_seed=True)
torch.save(accepted_payload,R/'accepted-seed.pt')
(R/'continuation-state.json').write_text(json.dumps(dict(working_step=working['step'],accepted_step=accepted['step'],optimizer_state_preserved=True,optimizer_parameter_names_preserved=True,data_queue_preserved='queue' in working,random_state_preserved='torch_rng' in working),indent=2),encoding='utf-8')
print('Integrated working and accepted seeds saved with optimizer/RNG/data queue preserved.',flush=True)
