from pathlib import Path
import json, torch
from research_model_runtime import load_research_runtime
from logical_rehearsal_cases import grade
torch.set_num_threads(1)
W = Path(__file__).resolve().parent
R = W / 'mixed-logical-rehearsal-20261023-v1'
runtime, guard, provenance = load_research_runtime()
cases = json.loads((R / 'dataset.json').read_text(encoding='utf-8'))['all_cases']
probes = [next(r for r in cases if r['kind'] == 'gate' and r['gate'] == op and r['answer'] == answer)
          for op, answer in [('NOT', 'U'), ('AND', 'F'), ('OR', 'T'), ('IMPLIES', 'U')]]
results = []
for row in probes:
    answer = runtime.answer(row['prompt'], max_new_tokens=40)
    guard.verify()
    results.append({**row, 'generated': answer['text'],
                    'correct': bool(grade(row, answer['text'], answer['ended_with_eos']))})
out = {'provenance': provenance, 'correct': sum(r['correct'] for r in results),
       'total': len(results), 'outputs': results, 'frozen_rules_unchanged': guard.verify()}
(R / 'next-tests-runtime-verification.json').write_text(json.dumps(out, ensure_ascii=False, indent=2), encoding='utf-8')
print(json.dumps(out, ensure_ascii=False), flush=True)
