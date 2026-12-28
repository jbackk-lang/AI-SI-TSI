"""Prove nonzero end-to-end gradients without changing any model weights."""
import json,torch
from pathlib import Path
from research_model_runtime import load_research_runtime
from logic_weight_guard import LogicWeightGuard
from source_role_groups import source_role_groups
W=Path(__file__).resolve().parent;R=W/'language-foundation-20261024-v1/joint-context-1';R.mkdir(exist_ok=True)
torch.set_num_threads(1)
runtime,old_guard,parent=load_research_runtime('latest_trained')
assert parent['sha256']=='baabdd5324127688377dfa17e03a5548ff3f9b27c4ffc110296b651cc283747b'
source=runtime.encoders.eval().requires_grad_(True);source.coupling_enabled=False;source.joint_gradients=True
guard=LogicWeightGuard(source);runtime.decoder.eval().requires_grad_(True)
row=json.loads((R.parent/'run-2/next-context-curriculum.json').read_text(encoding='utf-8'))['train'][0]
st=source._tokenizer;enc=st.encode(row['prompt'])
ids=[st.token_to_id('[BOS]'),st.token_to_id('[USER]')]+enc.ids+[st.token_to_id('[ASSISTANT]')]
x=torch.tensor([ids]);p=torch.tensor([len(ids)]);groups=torch.tensor([source_role_groups(row['prompt'],enc)])
parts=[core.represent(x,p,groups)[1] for core in source.cores]
assert all(h.requires_grad and h.grad_fn is not None for h in parts)
memory=torch.cat(parts,1);mask=torch.zeros(1,len(ids),dtype=torch.bool);mask[:,:2]=True;mask[:,-1]=True;pad=torch.cat([mask,mask],1)
tok=runtime.tokenizer;prefix=[tok.token_to_id('[BOS]'),tok.token_to_id('[USER]')]+tok.encode(row['prompt']).ids+[tok.token_to_id('[ASSISTANT]')]
target=tok.encode(row['answer']).ids+[tok.token_to_id('[EOS]')]
z=runtime.decoder(torch.tensor([prefix+target[:-1]]),memory,pad)[0,len(prefix)-1:]
loss=torch.nn.functional.cross_entropy(z,torch.tensor(target));loss.backward()
def gradient(module):
    tensors=[p.grad for p in module.parameters() if p.grad is not None]
    return dict(tensors=len(tensors),l2=sum(float(g.detach().square().sum()) for g in tensors)**.5)
report=dict(parent_sha256=parent['sha256'],loss=float(loss.detach()),memory_graph_attached=True,
    encoder_0=gradient(source.cores[0]),encoder_1=gradient(source.cores[1]),decoder=gradient(runtime.decoder),
    encoder_0_h512_gru=gradient(source.cores[0].retained.language.expansion_context),
    encoder_1_h512_gru=gradient(source.cores[1].retained.language.expansion_context),
    decoder_first_attention=gradient(runtime.decoder.blocks[0].qkv),
    decoder_output=gradient(runtime.decoder.output),
    frozen_rule_parameters=len(guard.reference),frozen_rules_unchanged=guard.verify(),
    optimizer_steps=0,weights_changed=False,internet_training=False)
for name in ['encoder_0','encoder_1','decoder','encoder_0_h512_gru','encoder_1_h512_gru','decoder_first_attention','decoder_output']:
    assert report[name]['l2']>0,name
(R/'gradient-audit.json').write_text(json.dumps(report,indent=2),encoding='utf-8')
print(json.dumps(report),flush=True)
