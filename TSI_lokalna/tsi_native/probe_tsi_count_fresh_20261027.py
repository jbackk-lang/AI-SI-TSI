"""Fresh counting controls against the current neural checkpoint, no training."""
import argparse
import hashlib
import json
import statistics
import time
from pathlib import Path
import torch
from tsi_clean_core import CleanTSI
from tsi_learning_lineage import training_head

parser=argparse.ArgumentParser();parser.add_argument('--encoding-audit',action='store_true');args=parser.parse_args()
root = Path(__file__).resolve().parent
state = json.loads((root / 'CIAGLY_TRENING_TSI.json').read_text(encoding='utf-8'))
assert not state.get('training_pid'), 'Wait for training to finish before final control'
torch.set_num_threads(2)
path, head = training_head(root)
checkpoint = torch.load(path, map_location='cpu', weights_only=True)
model = CleanTSI(**checkpoint['config'])
model.load_state_dict(checkpoint['weights'])
model.eval()
source = root / ('data/count_encoding_audit_20261027.json' if args.encoding_audit else 'data/count_fresh_audit_20261027.json')
rows = json.loads(source.read_text(encoding='utf-8'))['rows']
outputs = []
for row in rows:
    start = time.perf_counter()
    with torch.no_grad():
        answer = model.generate_raw(row['text'], 8, enrich_lexicon=False)
    outputs.append(dict(
        input=row['text'], expected=row['answer'], text=answer['text'],
        termination=answer['termination'],
        exact=answer['text'] == row['answer'] and answer['termination'] == 'model_eos',
        seconds=round(time.perf_counter() - start, 4),
    ))
report = dict(
    checkpoint=head, source_sha256=hashlib.sha256(source.read_bytes()).hexdigest(),
    exact=sum(row['exact'] for row in outputs), total=len(outputs),
    median_seconds=statistics.median(row['seconds'] for row in outputs),
    outputs=outputs, immutable_rules_unchanged=model.rules.verify(),
    training_performed=False, answer_substitution=False,
)
destination = path.parent / ('encoding-count-control.json' if args.encoding_audit else 'fresh-count-control.json')
destination.write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding='utf-8')
print(json.dumps(report, ensure_ascii=False, indent=2))
