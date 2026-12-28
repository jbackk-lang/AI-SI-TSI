from pathlib import Path
p=Path('work/tsi-native-source/check_full_text.py');s=p.read_text(encoding='utf-8')
s=s.replace("a,sel=model(x,p,g); trace=dict(model.trace)","a,sel=model(x,p,g); trace=dict(model.trace)\n    calls=[]\n    hook=model.retained.language.expansion_context.register_forward_hook(lambda *args:calls.append(1))\n    warm,_=model(x,p,g)\n    checks['cached_prompt_memory_bitwise']=torch.equal(a,warm) and len(calls)==0\n    model.load_state_dict(model.state_dict())\n    model(x,p,g)\n    checks['weight_load_invalidates_memory']=len(calls)==1\n    hook.remove()")
p.write_text(s,encoding='utf-8')
