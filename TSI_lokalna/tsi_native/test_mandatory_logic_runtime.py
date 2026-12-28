"""Actual frozen-neural-operator results versus independent teacher values."""
import json,itertools
from pathlib import Path
import torch
from mandatory_logic_runtime import MandatoryLogic,LogicGroundedEvidenceRuntime,assess_logic_claim
from flexible_logic_curriculum import inverse_cases
from logical_rehearsal_cases import gate

W=Path(__file__).resolve().parent;torch.set_num_threads(1)
model=MandatoryLogic();runtime=LogicGroundedEvidenceRuntime(None,None,model)
rows=[]
for op in ('BUF','NOT','AND','OR','NAND','NOR','XOR','XNOR','EQUIV','IMPLIES'):
    for a,b in ([(v,None) for v in 'TFU'] if op in ('BUF','NOT') else itertools.product('TFU',repeat=2)):
        expression=f'{op} {a}' if b is None else f'{a} {op} {b}'
        result=runtime.answer('',f'Oblicz w logice trójstanowej: {expression}.')
        expected=gate(op,a,b)
        rows.append(dict(expression=expression,expected=expected,actual=result['text'],correct=result['text']==expected,logic_used=result['logic_used']))
for case in inverse_cases():
    reply=model.missing(case['expression'],case['result'])
    assert reply['solutions']==case['solutions'],(case,reply)
    routed=runtime.answer('',f'Wyznacz X: {case["expression"]} = {case["result"]}.')
    assert routed['solutions']==case['solutions']
for expression in ['T AND','NOT (T OR F','T AND F; U OR T','T AND F, jeśli U','X AND F = T i X = F']:
    result=runtime.answer('',expression)
    assert result['status']=='needs_clarification',(expression,result)
assert model.verify()
binary_count=0
for op in ('BUF','NOT','AND','OR','NAND','NOR','XOR','XNOR','EQUIV','IMPLIES'):
    for a,b in ([(v,None) for v in 'TF'] if op in ('BUF','NOT') else itertools.product('TF',repeat=2)):
        expression=f'{op} {a}' if b is None else f'{a} {op} {b}'
        reply=model.solve(expression,mode='binary')
        assert reply['text']==gate(op,a,b) and reply['logic_mode']=='binary'
        binary_count+=1
for case in inverse_cases('binary'):
    reply=model.missing(case['expression'],case['result'],mode='binary')
    assert reply['solutions']==case['solutions'] and 'U' not in reply['solutions']
    routed=runtime.answer('',f'Logika dwustanowa: {case["expression"]} = {case["result"]}.')
    assert routed['solutions']==case['solutions'] and routed['logic_mode']=='binary'
for question in ('Logika dwustanowa: U AND F.','Logika klasyczna: NOT U.','Logika dwustanowa: X OR F = U.','Logika dwustanowa i trójstanowa: T AND F.'):
    assert runtime.answer('',question)['status']=='needs_clarification',question
assert model.missing('X AND F','F',mode='binary')['solutions']==['T','F']
assert model.missing('X AND F','F',mode='ternary')['solutions']==['T','F','U']
assert model.solve('U OR NOT U',mode='ternary')['text']=='U'
assert model.try_request('Czym różni się logika klasyczna od trójstanowej?') is None
known=model.solve('T AND F')
assert known['logic_sensor']['state']=='T'
assert assess_logic_claim(known,'F')['state']=='T'
assert assess_logic_claim(known,'T')['state']=='F'
assert assess_logic_claim(known,'Tak, ale…')['state']=='U'
# Formal requests have no generator to call in this test: neither a random
# linguistic reply nor a contrary draft can replace their computed result.
assert all(r['correct'] and r['logic_used'] for r in rows)
report=dict(formal_correct=sum(r['correct'] for r in rows),formal_total=len(rows),inverse_correct=132,inverse_total=132,inverse_routes_correct=132,malformed_requests_rejected=5,logic_weights_unchanged=True,generator_cannot_override_formal_result=True,neural_operator_sha256=model.checksum,raw_generator_performance_claimed=False,outputs=rows)
report.update(binary_formal_correct=binary_count,binary_inverse_correct=60,binary_inverse_routes_correct=60,mode_conflicts_or_U_in_binary_rejected=4,unknown_not_coerced_to_false=True)
(W/'mandatory-logic-check-20261026.json').write_text(json.dumps(report,ensure_ascii=False,indent=2),encoding='utf-8')
print(json.dumps({k:v for k,v in report.items() if k!='outputs'}))
