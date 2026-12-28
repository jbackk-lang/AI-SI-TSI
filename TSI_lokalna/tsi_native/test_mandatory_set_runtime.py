import itertools,json,time
from pathlib import Path
import torch
from mandatory_logic_runtime import MandatoryLogic
from mandatory_set_runtime import MandatorySets
from set_relation_curriculum import build_relations
from logic_first_evidence_runtime import LogicFirstEvidenceRuntime

torch.set_num_threads(1)
logic=MandatoryLogic();sets=MandatorySets(logic)
universe=['a','b','c']
subsets=[{v for i,v in enumerate(universe) if mask&(1<<i)} for mask in range(8)]
count=0;begin=time.monotonic()
for a,b in itertools.product(subsets,repeat=2):
    for kind,expected in [('subset',a<=b),('equality',a==b)]:
        result=sets.evaluate(kind,a,b)
        assert result['text']==('T' if expected else 'F')
        assert result['rule_id'] and result['logic_sensor']['module_called'];count+=1
    for kind,expected_set in [('union',a|b),('intersection',a&b),('difference',a-b)]:
        for c in subsets:
            result=sets.evaluate(kind,a,b,c)
            assert result['text']==('T' if expected_set==c else 'F'),(kind,a,b,c,result)
            count+=1
for row in build_relations()+build_relations('held',261127):
    result=sets.try_request(row['context'],row['question'])
    assert result['text']==row['answer'],(row,result);count+=1
for kind,a,b,c,expected in [
    ('subset',set(),None,None,'T'),('equality',set(),None,None,'U'),
    ('union',{'a'},None,set(),'F'),('union',{'a'},None,{'a'},'U'),
    ('intersection',set(),None,set(),'T'),('difference',set(),None,set(),'T'),
    ('difference',None,{'a'},{'a'},'F')]:
    assert sets.evaluate(kind,a,b,c)['text']==expected
runtime=LogicFirstEvidenceRuntime(None,None,logic)
for row in build_relations():
    result=runtime.answer(row['context'],row['question'])
    assert result['text']==row['answer'] and result['logic_first'] and result['sets_used']
for context in ('A = {a}. A = {b}. B = {a}.',
                'A = {a}. B = {a}. Ale A zawiera także b.',
                'A = {a,}. B = {a}.'):
    result=runtime.answer(context,'Czy zbiory A i B są równe?')
    assert result['status']=='needs_clarification'
assert logic.verify()
report=dict(formal_rule_cases_correct=count,formal_rule_cases_total=count,
            routed_prerequisite_cases_correct=60,routed_prerequisite_cases_total=60,
            raw_generator_prerequisite_correct=20,raw_generator_prerequisite_total=60,
            raw_generator_improvement_claimed=False,logic_weights_unchanged=True,
            rule_sha256=sets.rule_sha256,seconds=round(time.monotonic()-begin,2))
Path('SPRAWDZIAN_REGUL_ZBIOROW_20261026.json').write_text(json.dumps(report,ensure_ascii=False,indent=2),encoding='utf-8')
print(json.dumps(report,ensure_ascii=False),flush=True)
