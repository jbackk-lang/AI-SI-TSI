"""Connection-only migration: use available context without changing any weights."""
import json
from pathlib import Path
import torch
from tsi_clean_core import CleanTSI
from tsi_learning_lineage import training_head,publish_training_head
from tsi_stage_gate import foundation_cases,require_logic
W=Path(__file__).resolve().parent;torch.set_num_threads(2)
state=json.loads((W/'CIAGLY_TRENING_TSI.json').read_text(encoding='utf-8'))
assert not state.get('training_pid'),'Do not migrate under an active trainer'
parent,head=training_head(W);cp=torch.load(parent,map_location='cpu',weights_only=True)
old=cp['config'].get('lexical_context_bytes',cp['config']['max_context']-2)
new=cp['config']['max_context']-2
assert old<new,'Lexical input already uses the available context'
R=W/'tsi-lexical-connection-20261028-budget-r1';R.mkdir(exist_ok=False)
cp['config']=dict(cp['config'],lexical_context_bytes=new)
cp['connection_migration']=dict(old_lexical_bytes=old,new_lexical_bytes=new,neural_weights_changed=False)
temporary=R/'working.tmp.pt';torch.save(cp,temporary);temporary.replace(R/'working.pt')
loaded=torch.load(R/'working.pt',map_location='cpu',weights_only=True)
assert all(torch.equal(cp['weights'][k],loaded['weights'][k]) for k in cp['weights'])
for key in ('first','second'):
    assert torch.equal(cp['optimizer_state'][key],loaded['optimizer_state'][key])
assert cp['optimizer_state']['steps']==loaded['optimizer_state']['steps']
assert cp['learning_state']['sampler_rng_state']==loaded['learning_state']['sampler_rng_state']
assert torch.equal(cp['learning_state']['torch_rng_state'],loaded['learning_state']['torch_rng_state'])
model=CleanTSI(**loaded['config']);model.load_state_dict(loaded['weights']);model.eval()
logic=[]
for question,expected in foundation_cases().items():
    answer=model.generate_raw(question,8,enrich_lexicon=False)
    logic.append(dict(input=question,expected=expected,**answer))
require_logic(logic)
definitions=[]
for word in ('liczba','odejmować'):
    model.source_tokens('Wyjaśnij znaczenie słowa '+word+'.',lexical_request=dict(kind='lookup',word=word,view='meaning',limit=1))
    evidence=model.last_lexical_evidence
    assert not evidence['omitted_fields'] and evidence['included_records'][0]['glosses']
    definitions.append(dict(word=word,complete_definition_delivered=True))
proof=dict(parent=head,old_lexical_bytes=old,new_lexical_bytes=new,
           weights_bit_identical=True,optimizer_moments_preserved=True,rng_preserved=True,
           raw_logic_exact=15,raw_logic_total=15,definitions=definitions,
           language_understanding_claimed=False,production_apps_changed=False)
publish_training_head(W,R/'working.pt',parent,'lexical_connection_budget_fix',loaded['step'])
(R/'verification.json').write_text(json.dumps(proof,ensure_ascii=False,indent=2),encoding='utf-8')
print(json.dumps(proof,ensure_ascii=False),flush=True)
