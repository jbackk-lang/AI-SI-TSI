from pathlib import Path
import json, hashlib
W = Path(__file__).resolve().parent
R = W / 'mixed-logical-rehearsal-20261023-v1'
report = json.loads((R / 'report.json').read_text(encoding='utf-8'))

def record(path, qualified):
    return {'checkpoint': str(path.relative_to(W)),
            'sha256': hashlib.sha256(path.read_bytes()).hexdigest(),
            'qualified_on_protected_48': qualified,
            'purpose': 'Research tests only; not an application deployment'}

manifest = {'latest_trained': record(R / 'snapshot-24.pt', report['selected_step'] == 24),
            'accepted': record(R / 'candidate.pt', True),
            'selected_step': report['selected_step'],
            'selection_scope': 'Protected 48 answers; gate scores reported separately.',
            'default_for_subsequent_research_tests': 'accepted' if report['selected_step'] else 'latest_trained'}
(W / 'MODEL_FOR_NEXT_TESTS.json').write_text(json.dumps(manifest, ensure_ascii=False, indent=2), encoding='utf-8')
print(json.dumps(manifest, ensure_ascii=False))
