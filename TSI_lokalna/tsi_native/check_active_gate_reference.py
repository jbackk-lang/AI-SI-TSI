from pathlib import Path
import json, torch
from research_model_runtime import load_research_runtime
from logical_rehearsal_cases import grade, oracle_checks
from frozen_gate_reference import TABLE_SHA256
torch.set_num_threads(1)
W = Path(__file__).resolve().parent
R = W / 'mixed-logical-rehearsal-20261023-v1'
runtime, guard, provenance = load_research_runtime('latest_trained')
data = json.loads((R/'dataset.json').read_text(encoding='utf-8'))
cases = [r for r in data['all_cases'] if r['kind'] == 'gate']
assert len(cases) == 69 and oracle_checks() == 60
rows = []
for i, row in enumerate(cases, 1):
    raw = runtime.answer(row['prompt'], max_new_tokens=40)
    informed = runtime.answer(row['prompt'], max_new_tokens=40,
                              gate_reference={'gate': row['gate'], 'operands': row['operands'],
                                              'source_id': 1 if i % 2 else 2})
    guard.verify()
    assert informed['gate_reference']['value'] == row['answer']
    assert informed['gate_reference']['table_sha256'] == TABLE_SHA256
    rows.append({**row, 'raw': raw, 'with_reference': informed,
                 'raw_correct': bool(grade(row, raw['text'], raw['ended_with_eos'])),
                 'reference_correct': bool(grade(row, informed['text'], informed['ended_with_eos']))})
    if i % 9 == 0:
        print(json.dumps({'completed': i, 'total': len(cases)}, ensure_ascii=False), flush=True)
result = {'provenance': provenance, 'raw_correct': sum(r['raw_correct'] for r in rows),
          'with_reference_correct': sum(r['reference_correct'] for r in rows), 'total': len(rows),
          'reference_always_mathematically_correct': True, 'reference_table_sha256': TABLE_SHA256,
          'native_output_not_replaced': True, 'outputs': rows,
          'scope': 'Same updated weights; only encoder input gains immutable truth-matrix evidence. Decoder receives original question, not the reference result in its own token prefix.'}
(R/'active-reference-comparison.json').write_text(json.dumps(result, ensure_ascii=False, indent=2), encoding='utf-8')
print(json.dumps({k:v for k,v in result.items() if k!='outputs'}, ensure_ascii=False), flush=True)
