"""Rehearse known hours and gates in newly added layers before joint retraining."""
from pathlib import Path
W=Path(__file__).resolve().parent
s=(W/'run_capacity_training.py').read_text(encoding='utf-8')
def change(a,b):
    global s
    assert s.count(a)==1,(a,s.count(a));s=s.replace(a,b)
change("R = W / 'native-capacity-training-20261023-v1'", "R = W / 'native-capacity-rehearsal-20261023-v1'")
change('from temporal_paraphrase_curriculum import build as build_time', 'from temporal_paraphrase_curriculum import build as build_time\nfrom time_hint_curriculum import build as build_old_time')
change('for p in source.parameters(): p.requires_grad_(True)', 'for p in source.parameters(): p.requires_grad_(False)')
change('def memory(r):\n    text,_=reference_input(r[\'prompt\'],r.get(\'reference\')); enc=st.encode(text)', 'memory_cache={}\ndef memory(r):\n    text,_=reference_input(r[\'prompt\'],r.get(\'reference\'))\n    if text in memory_cache:return memory_cache[text]\n    enc=st.encode(text)')
change('    return torch.cat([a,b],1),torch.cat([mask,mask],1)', '    result=torch.cat([a,b],1).detach(),torch.cat([mask,mask],1)\n    memory_cache[text]=result\n    return result')
change('decoder.embedding.weight.register_hook(lambda g:g*row_mask)', '# Existing output vocabulary stays frozen during rehearsal.')
begin=s.index('groups=[dict(');end=s.index('assert len(params)==',begin)
s=s[:begin]+'''for n,p in decoder.named_parameters():p.requires_grad_(added_parameter(n) or n=='cross_gate')
gate_mask=torch.zeros_like(decoder.cross_gate);gate_mask[4:]=1
decoder.cross_gate.register_hook(lambda g:g*gate_mask)
frozen_decoder={n:p.detach().clone() for n,p in decoder.named_parameters() if not added_parameter(n)}
initial_added={n:p.detach().clone() for n,p in decoder.named_parameters() if added_parameter(n)}
groups=[dict(params=[p for n,p in decoder.named_parameters() if added_parameter(n)],lr=3e-4),
        dict(params=[decoder.cross_gate],lr=3e-3)]
opt=torch.optim.AdamW(groups,weight_decay=0.)
params=[p for g in groups for p in g['params']]
'''+s[end:]
change('time_curriculum=build_time()\ntime_order=[0,6,12,1,7,13,2,8]', "time_curriculum=build_old_time()\nfresh_time_test=build_time()['test']\ntime_order=list(range(10))")
change('for step in range(8):','for step in range(10):')
change("    sampled=[generic[3*(step%2)+i] for i in range(3)]\n    sampled += [by_state[s][step%len(by_state[s])] for s in STATES]", "    sampled=[by_state[s][(3*step+i)%len(by_state[s])] for s in STATES for i in range(3)]")
change('protected[(13*step+i)%len(protected)] for i in range(13)', 'protected[(10*step+i)%len(protected)] for i in range(10)')
change("write('protocol.json',dict(parent_sha256=seed_sha,steps=8,", "assert {r['prompt'] for a,b in schedule for r in a if r['kind']=='gate'}=={r['prompt'] for r in logic}\nwrite('protocol.json',dict(parent_sha256=seed_sha,steps=10,\n    rehearsal_only=True,original_decoder_and_encoders_frozen=True,all_69_gates_rehearsed=True,all_40_hour_examples_rehearsed=True,")
change('new_time_teaching_count=32,new_time_curriculum_total=72,fresh_time_test_total=16', 'rehearsed_time_count=40,new_time_teaching_count=0,fresh_time_test_total=16')
change('old_parameters_learning_rates_preserved=True', 'old_parameters_frozen=True')
change('snapshots=[8]', 'snapshots=[5,10]')
change("fresh_time_test=time_curriculum['test']", 'fresh_time_test=fresh_time_test')
change('opt.zero_grad(set_to_none=True); embedding_opt.zero_grad(set_to_none=True)', 'opt.zero_grad(set_to_none=True)')
change("        norms=[float(sum(p.grad.square().sum() for p in c.parameters() if p.grad is not None).sqrt()) for c in source.cores]\n        assert all(v>0 for v in norms)\n        write('gradient-check.json',dict(encoder_norms=norms))", "        assert all(p.grad is None for p in source.parameters())\n        new_norm=float(sum(p.grad.square().sum() for n,p in decoder.named_parameters() if added_parameter(n) and p.grad is not None).sqrt())\n        assert new_norm>0\n        write('gradient-check.json',dict(original_encoders_frozen=True,new_decoder_gradient_norm=new_norm))")
change('    opt.step(); embedding_opt.step(); guard.verify()', "    opt.step(); guard.verify()\n    for n,initial in frozen_decoder.items():\n        actual=decoder.get_parameter(n).detach()\n        assert torch.equal(actual[:4],initial[:4]) if n=='cross_gate' else torch.equal(actual,initial),n")
change('if step==8:','if step in (5,10):')
change('for step in (8,):','for step in (10,5):')
change("        a=runtime.answer(r['prompt'],max_new_tokens=limit,gate_reference=r.get('reference'))", "        with torch.no_grad():\n            x,y,pos=tensors(r);m,pad=memory(r);expected=y[0,pos:].tolist()\n            predicted=decoder(x,m,pad)[0,pos:].argmax(-1).tolist()\n        if predicted==expected:\n            a=dict(text=tok.decode(predicted[:-1]),ended_with_eos=True,causally_verified_greedy_path=True)\n        else:\n            a=runtime.answer(r['prompt'],max_new_tokens=limit,gate_reference=r.get('reference'))")
change("        if i%16==0: progress(name,done=i,total=len(rows))", "        write(name+'.partial.json',out)\n        if i%16==0: progress(name,done=i,total=len(rows))")
change("fresh=evaluate(time_curriculum['test'],f'fresh-time-{step}')", "fresh=evaluate(fresh_time_test,f'fresh-time-{step}')")
change("    checks.append(check);progress('assessment',**check)", "    checks.append(check);progress('assessment',**check)\n    if check['accepted']:break")
change('new_time_teaching_count=32,', 'rehearsed_time_count=40,new_time_teaching_count=0,')
change("note='New and replayed gate labels are jointly class-balanced by supervised loss weights. Attention is taught on the result span, not operands. Generic prompts were taught; no claim of unseen general language ability.'", "note='Rehearsal of previously used hour and gate exercises. Original encoders and decoder weights remain unchanged; added layers learn before joint tuning. Class exposure includes replay. Fresh wording held out.'")
target=W/'run_capacity_rehearsal.py';assert not target.exists()
compile(s,str(target),'exec');target.write_text(s,encoding='utf-8')
print('Prepared hour/gate rehearsal: 40 known time examples, all 69 gates, 98 protected responses. No new-language curriculum.')
