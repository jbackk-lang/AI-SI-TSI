"""Construct a separate, auditable experiment; leave the running script intact."""
from pathlib import Path
W=Path(__file__).resolve().parent
s=(W/'run_native_state_repair.py').read_text(encoding='utf-8')
def change(a,b):
    global s
    assert s.count(a)==1,(a,s.count(a));s=s.replace(a,b)
change("R = W / 'native-state-repair-20261023-v1'", "R = W / 'native-state-repair-balanced-20261023-v2'")
change('from state_loss import state_loss', 'from state_loss import state_loss\nfrom reference_attention_target import reference_positions')
change("parent = W/registry['accepted']['checkpoint']", "assert registry['accepted']['sha256']=='abf9fdcfca34e146372a1afc567bf08e3628e8a94e173e462db2689ef07400c7'\nparent = W/registry['accepted']['checkpoint']")
change('for step in range(16):','for step in range(8):')
change('protected[(7*step+i)%len(protected)] for i in range(7)', 'protected[(13*step+i)%len(protected)] for i in range(13)')
change("write('protocol.json',dict(parent_sha256=registry['accepted']['sha256'],steps=16,", "exposure=collections.Counter(r['answer'] for a,b in schedule for r in a+b if r['kind']=='gate')\nclass_weights={s:max(exposure.values())/exposure[s] for s in STATES}\nwrite('protocol.json',dict(parent_sha256=registry['accepted']['sha256'],steps=8,\n    actual_gate_exposure=dict(exposure), supervised_class_weights=class_weights, attention_result_span_coefficient=.3,")
change('snapshots=[8,16]', 'snapshots=[8]')
change("    value=F.cross_entropy(logits.flatten(0,1),y.flatten(),ignore_index=-100)\n    if r['kind']=='gate': value=value+state_loss(logits[0,pos],tok,r['answer'])", "    value=F.cross_entropy(logits.flatten(0,1),y.flatten(),ignore_index=-100)\n    if r['kind']=='gate':\n        value=(value+state_loss(logits[0,pos],tok,r['answer']))*class_weights[r['answer']]\n        text,_=reference_input(r['prompt'],r['reference']); enc=st.encode(text)\n        indices=reference_positions(text,enc,m.shape[1]//2,r['answer'])\n        mass=decoder.cross_attention_weights[-1][0,pos,indices].sum()\n        value=value-.3*mass.clamp_min(1e-8).log()")
change("    opt.zero_grad(set_to_none=True); embedding_opt.zero_grad(set_to_none=True)", "    decoder.capture_cross_attention=True\n    opt.zero_grad(set_to_none=True); embedding_opt.zero_grad(set_to_none=True)")
change('if step in (8,16):','if step==8:')
change('for step in (16,8):','decoder.capture_cross_attention=False\nfor step in (8,):')
change("note='Generic prompts were taught. Logic tests share controlled templates. Temporal set was previously inspected. No claim of unseen general language ability.'", "note='New and replayed gate labels are jointly class-balanced by supervised loss weights. Attention is taught on the result span, not operands. Generic prompts were taught; no claim of unseen general language ability.'")
compile(s,'run_native_state_repair_balanced.py','exec')
target=W/'run_native_state_repair_balanced.py'
assert not target.exists()
target.write_text(s,encoding='utf-8')
print('Prepared separate balanced-result-attention experiment; not started.')
