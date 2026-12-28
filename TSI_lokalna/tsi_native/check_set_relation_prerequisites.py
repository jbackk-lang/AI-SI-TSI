"""Raw TSI prerequisites: no formal solver, no verifier answer replacement."""
import json,time,hashlib
from pathlib import Path
from collections import Counter
import torch
from set_relation_curriculum import build_relations,RELATIONS
from flexible_logic_curriculum import correct_logic
from evidence_generator import load_evidence_generator,answer_source

W=Path(__file__).resolve().parent
torch.set_num_threads(1)
path=W/'integrated-continuous-1793047647-5/latest-training.pt'
model,tok=load_evidence_generator(path)
data=build_relations()
assert Counter(r['answer'] for r in data)==dict(T=20,F=20,U=20)
outputs=[];begin=time.monotonic()
for i,row in enumerate(data):
    start=time.perf_counter()
    reply=answer_source(model,tok,row['context'],row['question'],max_tokens=8)
    outputs.append({**row,**reply,'correct':correct_logic(reply['text'],row['answer'],reply['termination']),
                    'milliseconds':round((time.perf_counter()-start)*1000,2)})
    if (i+1)%10==0:print(json.dumps(dict(done=i+1,total=60,correct=sum(r['correct'] for r in outputs)),ensure_ascii=False),flush=True)
by_relation={kind:dict(correct=sum(r['correct'] for r in outputs if r['relation']==kind),total=10) for kind in RELATIONS}
by_value={v:dict(correct=sum(r['correct'] for r in outputs if r['answer']==v),total=20) for v in 'TFU'}
score=sum(r['correct'] for r in outputs)
# Prerequisite mastery needs each relation, not merely beating constant guesses.
passed=score>=48 and all(v['correct']>=8 for v in by_relation.values()) and all(v['correct']>=14 for v in by_value.values())
report=dict(checkpoint=str(path.relative_to(W)),sha256=hashlib.sha256(path.read_bytes()).hexdigest(),
            correct=score,total=60,constant_answer_baseline=20,by_relation=by_relation,by_value=by_value,
            prerequisite_passed=passed,threshold=dict(overall=48,each_relation=8,each_value=14),
            proposed_next_stage='larger_sets' if passed else 'set_relation_foundations',
            measurement='raw_generator_without_solver_or_output_replacement',
            seconds=round(time.monotonic()-begin,2),outputs=outputs)
(W/'SPRAWDZIAN_RELACJI_ZBIOROW_20261026.json').write_text(json.dumps(report,ensure_ascii=False,indent=2),encoding='utf-8')
print(json.dumps({k:v for k,v in report.items() if k!='outputs'},ensure_ascii=False),flush=True)
