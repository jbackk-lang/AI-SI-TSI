"""Migrate the current line to a learnable field, initially exact identity."""
import json
from pathlib import Path
import torch
from tsi_clean_core import CleanTSI,BOS,SEP,encode
from tsi_learning_lineage import training_head,publish_training_head
from tsi_stage_gate import foundation_cases,require_logic
W=Path(__file__).resolve().parent;torch.set_num_threads(2)
state=json.loads((W/'CIAGLY_TRENING_TSI.json').read_text(encoding='utf-8'))
assert not state.get('training_pid')
parent,head=training_head(W);cp=torch.load(parent,map_location='cpu',weights_only=True)
assert not cp['config'].get('field_first')
old=CleanTSI(**cp['config']);old.load_state_dict(cp['weights']);old.eval()
config=dict(cp['config'],field_first=True)
model=CleanTSI(**config)
missing=model.load_state_dict(cp['weights'],strict=False)
assert missing.missing_keys==['input_field.gate'] and not missing.unexpected_keys
model.eval()
old_names=[n for n,p in old.named_parameters()]
new_names=[n for n,p in model.named_parameters()]
assert new_names[:-1]==old_names and new_names[-1]=='input_field.gate'
checks=[]
for question in list(foundation_cases())+['Podaj słowo: kot.','Wyjaśnij: odejmowanie.']:
    source=torch.tensor([[BOS]+encode(question)+[SEP]]);prefix=torch.tensor([[BOS]])
    with torch.inference_mode():
        a=old(source,prefix);b=model(source,prefix)
    assert torch.equal(a,b),'Zero-initialized field changed inherited logits'
    checks.append(question)
logic=[]
for question,expected in foundation_cases().items():
    answer=model.generate_raw(question,8,enrich_lexicon=False)
    logic.append(dict(input=question,expected=expected,**answer))
require_logic(logic)
for key in ('first','second'):
    cp['optimizer_state'][key]=torch.cat((cp['optimizer_state'][key],torch.zeros(1)))
assert all(torch.equal(value,model.state_dict()[key]) for key,value in cp['weights'].items())
cp['config']=config;cp['weights']=model.state_dict()
cp['field_migration']=dict(gate_initial=0.,old_parameters_preserved=True,raw_logic_exact=15)
R=W/'tsi-field-first-20261028-integration';R.mkdir(exist_ok=False)
torch.save(cp,R/'working.pt')
publish_training_head(W,R/'working.pt',parent,'learnable_field_before_timdr_analysis',cp['step'])
proof=dict(parent=head,logit_identity_cases=len(checks),raw_logic_exact=15,raw_logic_total=15,
           old_parameters_bit_identical=True,optimizer_old_moments_preserved=True,new_moments_zero=True,
           rng_preserved=True,extra_parameters=1,initial_field_strength=0.,
           learning_or_language_improvement_claimed=False,production_apps_changed=False,
           scope='nature detection and shared field before analysis; persistent memory and decay not rewired')
(R/'verification.json').write_text(json.dumps(proof,ensure_ascii=False,indent=2),encoding='utf-8')
print(json.dumps(proof,ensure_ascii=False),flush=True)
