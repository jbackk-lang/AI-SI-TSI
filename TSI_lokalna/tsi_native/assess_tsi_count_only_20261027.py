"""Report real counting replies, including per-number confusion and baseline."""
import json
from collections import Counter
from pathlib import Path
import argparse

parser = argparse.ArgumentParser()
parser.add_argument('run')
args = parser.parse_args()
root = Path(__file__).resolve().parent
run = (root / args.run).resolve()
if not run.is_relative_to(root):
    raise ValueError('Run must stay inside training workspace')
report = json.loads((run / 'assessment.json').read_text(encoding='utf-8'))


def summarize(rows):
    classes = {}
    for value in '0123':
        group = [row for row in rows if row['expected'] == value]
        classes[value] = dict(
            correct=sum(row['exact'] for row in group),
            total=len(group),
            answers=dict(Counter(row['text'] for row in group)),
        )
    rates = [g['correct'] / g['total'] for g in classes.values() if g['total']]
    return dict(
        correct=sum(row['exact'] for row in rows), total=len(rows),
        by_number=classes,
        balanced_accuracy=sum(rates) / len(rates) if rates else None,
        constant_answer_balanced_baseline=0.25,
        answers=dict(Counter(row['text'] for row in rows)),
    )


train_inputs = {row['input'] for row in report['after']['outputs']}
assert not train_inputs.intersection(row['input'] for row in report['held']['outputs'])
for split in ('after', 'held'):
    for row in report[split]['outputs']:
        collection = row['input'].split('[', 1)[1].split(']', 1)[0]
        assert int(row['expected']) == sum(c in '●■▲' for c in collection)

result = dict(
    baseline=summarize(report['before']['outputs']),
    train=summarize(report['after']['outputs']),
    unseen_shape_or_spacing=summarize(report['held']['outputs']),
    neural_logic_correct=report['protected_logic_exact'],
    neural_logic_total=report['logic_total'],
    immutable_rules_unchanged=report['immutable_rules_unchanged'],
    raw_outputs_in='assessment.json',
    production_changed=False,
)
(run / 'count-assessment.json').write_text(
    json.dumps(result, ensure_ascii=False, indent=2), encoding='utf-8')
print(json.dumps(result, ensure_ascii=False, indent=2))
