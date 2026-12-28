import json,random
from pathlib import Path
from variant_curriculum_20261103 import VariantCurriculum

rows=[dict(source=f'{label}:{i}',answer=label) for label,size in [('a',7),('b',3)] for i in range(size)]
rng=random.Random(441);schedule=VariantCurriculum(rows,rng)
seen=[schedule.next('a')['source'] for _ in range(7)]
assert len(set(seen))==7
for _ in range(2):schedule.next('b')
state=schedule.export();rng_state=rng.getstate()
expected=[schedule.next(label)['source'] for label in ['a','b','a','b','b','a','a']]
restored_rng=random.Random();restored_rng.setstate(rng_state)
restored=VariantCurriculum(rows,restored_rng,json.loads(json.dumps(state)))
actual=[restored.next(label)['source'] for label in ['a','b','a','b','b','a','a']]
assert actual==expected
report=dict(all_variants_covered_before_repetition=True,checkpoint_restores_exact_next_lessons=True,passed=True)
Path(__file__).with_name('VARIANT_CURRICULUM_CHECK_20261103.json').write_text(json.dumps(report,indent=2),encoding='utf-8')
print(json.dumps(report))
