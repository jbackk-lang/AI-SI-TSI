"""Trace whether domain math modules execute during actual failing neural answers."""
from pathlib import Path
import json,sys,collections,torch
from research_model_runtime import load_research_runtime
W=Path(__file__).resolve().parent;R=W/'consolidation-20261024-v1'
torch.set_num_threads(1)
rt,guard,info=load_research_runtime('latest_trained')
rows=json.loads((R/'logic-8.json').read_text(encoding='utf-8'))
selected=[next(r for r in rows if r['answer']=='F' and r['generated'].strip()=='T'),
          next(r for r in rows if r['answer']=='F' and r['generated'].strip()=='U'),
          next(r for r in rows if r['answer']=='U' and not r['correct'])]
calls=collections.Counter();math_calls=collections.Counter();first_sympy_stack=[];phase='cold'
per_phase={'cold':collections.Counter(),'warm':collections.Counter()}
def profile(frame,event,arg):
    if event!='call':return
    module=frame.f_globals.get('__name__','');name=frame.f_code.co_name
    if module in ('direct_decoder_runtime','cross_attention_decoder','frozen_gate_reference'):
        calls[module+'.'+name]+=1
    if module.startswith('sympy') or module.rsplit('.',1)[-1] in (
        'math_student_joint','math_context_joint','tsi_scientific','goal_tools'):
        math_calls[module+'.'+name]+=1
        per_phase[phase][module+'.'+name]+=1
        if module.startswith('sympy') and not first_sympy_stack:
            f=frame.f_back
            for _ in range(80):
                if f is None:break
                m=f.f_globals.get('__name__','')
                if not m.startswith(('sympy','importlib','_frozen_importlib')):
                    first_sympy_stack.append(m+'.'+f.f_code.co_name)
                f=f.f_back
outputs=[]
for r in selected:
    sys.setprofile(profile)
    try:a=rt.answer(r['prompt'],gate_reference=r['reference'],max_new_tokens=8)
    finally:sys.setprofile(None)
    outputs.append(dict(prompt=r['prompt'],expected=r['answer'],previous=r['generated'],
        generated=a['text'],ended_with_eos=a['ended_with_eos']))
phase='warm';warm_outputs=[]
for r in selected:
    sys.setprofile(profile)
    try:a=rt.answer(r['prompt'],gate_reference=r['reference'],max_new_tokens=8)
    finally:sys.setprofile(None)
    warm_outputs.append(a['text'])
guard.verify()
result=dict(date='2026-10-24',checkpoint_sha256=info['loaded_sha256'],
    encoder_class=type(rt.encoders).__name__,
    explicit_math_parameter_names=[n for n,p in rt.encoders.named_parameters() if n.startswith(('math_adapters.','math_input_encoders.','math_input_projections.','math_role_heads.'))],
    traced_calls=dict(calls),domain_math_calls=dict(math_calls),outputs=outputs,
    sympy_first_external_stack=first_sympy_stack,
    cold_math_call_total=sum(per_phase['cold'].values()),warm_math_calls=dict(per_phase['warm']),
    warm_outputs=warm_outputs,
    scope='Three actual failing neural outputs; current inference only, not a claim about all historical training influences or the application tool route.')
result['raw_outputs_reproduced']=all(r['generated']==r['previous'] for r in outputs)
result['warm_outputs_reproduced']=warm_outputs==[r['previous'] for r in outputs]
(R/'math-path-audit.json').write_text(json.dumps(result,ensure_ascii=False,indent=2),encoding='utf-8')
print(json.dumps({k:v for k,v in result.items() if k not in ('domain_math_calls','outputs')},ensure_ascii=False))
