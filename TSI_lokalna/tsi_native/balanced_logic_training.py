"""Training-only balancing and raw reply scoring; never changes inference."""
import math
from collections import Counter
import random


def balanced_pack(rows, per_class=20, seed=261026):
    rng = random.Random(seed)
    groups = {label: [r for r in rows if r['kind'] == 'gate' and r['answer'] == label] for label in 'TFU'}
    assert all(len(group) >= per_class for group in groups.values())
    result = [r for group in groups.values() for r in rng.sample(group, per_class)]
    rng.shuffle(result)
    assert len({r['id'] for r in result}) == 3 * per_class
    return result


def balanced_lessons(rows, rng, step):
    # Equal scalar classes on EVERY update, not just across the whole corpus.
    result = [rng.choice([r for r in rows if r['kind'] != 'inverse' and r['answer'] == label]) for label in 'TFU']
    if step % 4 == 0:
        inverse = [r for r in rows if r['kind'] == 'inverse']
        cardinality = (step // 4) % 3
        group = [r for r in inverse if min(len(r['solutions']), 2) == cardinality]
        result.append(rng.choice(group))
    if step % 20 == 0:
        result.append(rng.choice([r for r in rows if r['kind'] == 'mode_error']))
    rng.shuffle(result)
    return result


def pack_quality(outputs):
    gates = [r for r in outputs if r['kind'] == 'gate' and r['answer'] in 'TFU']
    counts = Counter(r['answer'] for r in gates)
    correct = Counter(r['answer'] for r in gates if r['correct'])
    total = len(gates)
    score = sum(correct.values())
    recall = {v: correct[v] / counts[v] if counts[v] else 0.0 for v in 'TFU'}
    p = sum(math.comb(total, k) * (1/3)**k * (2/3)**(total-k) for k in range(score, total+1)) if total else 1.0
    return dict(correct=score, total=total, class_total=dict(counts),
                class_correct={v: correct[v] for v in 'TFU'}, recall=recall,
                macro_recall=sum(recall.values())/3,
                constant_answer_baseline=max(counts.values(), default=0),
                prediction_counts=dict(Counter(r['text'] for r in gates)),
                random_guess_tail_probability=p,
                passed=(total == 60 and all(counts[v] == 20 for v in 'TFU')
                        and score >= 28 and all(correct[v] >= 6 for v in 'TFU')))
