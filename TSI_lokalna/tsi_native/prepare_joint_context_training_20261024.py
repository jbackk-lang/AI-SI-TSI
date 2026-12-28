"""Prepare actual encoder+decoder backprop with rule invariance and fresh memory."""
from pathlib import Path
import json
W=Path(__file__).resolve().parent
source=(W/'train_full_generator_context_20261024.py').read_text(encoding='utf-8')
source=source.replace("assert parent['sha256']=='baabdd5324127688377dfa17e03a5548ff3f9b27c4ffc110296b651cc283747b','Use the same parent for comparison'\n",'')
source=source.replace('source=runtime.encoders.eval().requires_grad_(False);source.coupling_enabled=False',
    'source=runtime.encoders.eval().requires_grad_(True);source.coupling_enabled=False;source.joint_gradients=True\nfrom logic_weight_guard import LogicWeightGuard\nguard=LogicWeightGuard(source)')
start=source.index('cache={}');end=source.index('def tensors(row):',start)
memory='''cache={}
def memory(text):
    # Cache immutable token IDs, never hidden states while encoders are learning.
    if text not in cache:
        enc=st.encode(text);ids=[st.token_to_id('[BOS]'),st.token_to_id('[USER]')]+enc.ids+[st.token_to_id('[ASSISTANT]')]
        if len(ids)>=source.config['context']:raise ValueError('Source context overflow')
        mask=torch.zeros(1,len(ids),dtype=torch.bool);mask[:,:2]=True;mask[:,-1]=True
        cache[text]=(torch.tensor([ids]),torch.tensor([len(ids)]),torch.tensor([source_role_groups(text,enc)]),torch.cat([mask,mask],1))
    x,p,groups,pad=[value.clone() for value in cache[text]]
    h=torch.cat([c.represent(x,p,groups)[1] for c in source.cores],1)
    if torch.is_grad_enabled():assert h.requires_grad and h.grad_fn is not None,'Encoder graph detached'
    return h,pad
'''
source=source[:start]+memory+source[end:]
source=source.replace("    cp.update(generator_config=decoder.config", "    encoder_checkpoint=copy.deepcopy(base['encoder_checkpoint'])\n    encoder_checkpoint.update(weights=copy.deepcopy(source.state_dict()),joint_gradients=True,coupling_enabled=False)\n    cp.update(encoder_checkpoint=encoder_checkpoint,frozen_logic_policy=guard.manifest(),generator_config=decoder.config")
source=source.replace("chosen=torch.load(R/best['checkpoint'],weights_only=True,map_location='cpu');decoder.load_state_dict(chosen['generator_weights'])", "chosen=torch.load(R/best['checkpoint'],weights_only=True,map_location='cpu');source.load_state_dict(chosen['encoder_checkpoint']['weights']);decoder.load_state_dict(chosen['generator_weights'])")
source=source.replace("trainable='Entire native decoder; original layers, input embedding, positions and normalization use lower learning rate'", "trainable='Both source encoders including H512 context memories, plus the entire native decoder'")
source=source.replace("frozen='Both source encoders and their logical/schema matrices'", "frozen='Only the explicit logical/schema matrices; hidden states are recomputed with gradients for training'")
source=source.replace('max_updates=120,max_seconds=480','max_updates=60,max_seconds=600')
source=source.replace('range(1,121)','range(1,61)').replace('>=480','>=600').replace('step%10==0','step%5==0')
source=source.replace("optimizer=torch.optim.AdamW([dict(params=slow,lr=.000005)", "encoder_parameters=[p for p in source.parameters() if p.requires_grad]\nall_trainable=encoder_parameters+[p for p in decoder.parameters() if p.requires_grad]\noptimizer=torch.optim.AdamW([dict(params=encoder_parameters,lr=.000001),dict(params=slow,lr=.000005)")
source=source.replace("correction=torch.optim.AdamW([dict(params=slow,lr=.000002)", "correction=torch.optim.AdamW([dict(params=encoder_parameters,lr=.000001),dict(params=slow,lr=.000002)")
source=source.replace("[p for p in decoder.parameters() if p.requires_grad],1.", "all_trainable,1.")
insert='''# Assert the real training path is differentiable for both encoders.
source.zero_grad(set_to_none=True);decoder.zero_grad(set_to_none=True)
probe=loss(grammar[0],False);probe.backward()
def gradient(module):
    tensors=[p.grad for p in module.parameters() if p.grad is not None]
    return dict(tensors=len(tensors),l2=sum(float(g.detach().square().sum()) for g in tensors)**.5)
gradient_audit=dict(encoder_0=gradient(source.cores[0]),encoder_1=gradient(source.cores[1]),
    encoder_0_h512=gradient(source.cores[0].retained.language.expansion_context),
    encoder_1_h512=gradient(source.cores[1].retained.language.expansion_context),decoder=gradient(decoder),
    logical_matrices_unchanged=guard.verify(),hidden_state_cache_used=False)
for name in ('encoder_0','encoder_1','encoder_0_h512','encoder_1_h512','decoder'):
    assert gradient_audit[name]['l2']>0,name
(R/'training-gradient-audit.json').write_text(json.dumps(gradient_audit,indent=2),encoding='utf-8')
print(json.dumps(dict(phase='joint_gradients_verified',**gradient_audit)),flush=True)
source.zero_grad(set_to_none=True);decoder.zero_grad(set_to_none=True)
'''
source=source.replace('stage=0;history=[];',insert+'stage=0;history=[];')
source=source.replace('    decoder.eval();optimizer.zero_grad(set_to_none=True)', '    source.eval();decoder.eval();optimizer.zero_grad(set_to_none=True)')
assert '@torch.inference_mode()\ndef memory' not in source
assert 'encoder_checkpoint.update(weights=copy.deepcopy(source.state_dict())' in source
assert 'encoder_parameters,lr=.000001' in source
compile(source,'train_joint_context_20261024.py','exec')
target=W/'train_joint_context_20261024.py'
if target.exists():assert target.read_text(encoding='utf-8')==source
else:target.write_text(source,encoding='utf-8')
plan=dict(parent_sha256='baabdd5324127688377dfa17e03a5548ff3f9b27c4ffc110296b651cc283747b',
    training='Both encoders and the full generator',encoder_learning_rate=.000001,old_decoder_learning_rate=.000005,
    hidden_state_cache=False,input_id_cache=True,explicit_rule_matrices_frozen=True,
    protection='48 old plus 8 newly mastered answers',held_out_used_for_optimization=False,
    max_updates=60,max_seconds=600,default_deployed=False,
    reason='Joint training authorized by user; encoder gradient path checked before optimization')
(W/'language-foundation-20261024-v1/joint-context-1/plan.json').write_text(json.dumps(plan,indent=2),encoding='utf-8')
print(json.dumps(plan))
