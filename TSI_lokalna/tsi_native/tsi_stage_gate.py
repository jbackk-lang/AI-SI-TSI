"""Learning prerequisites checked against raw replies and fixed truth tables."""
import itertools
import json
from pathlib import Path


def foundation_cases():
    path = Path(__file__).resolve().parent / 'data/logic_rules.json'
    rules = json.loads(path.read_text(encoding='utf-8'))['modes']
    cases = {}
    for mode, ops, states in [('ternary', ['BUF'], 'TFU'),
                              ('binary', ['BUF', 'NOT', 'AND', 'OR'], 'TF')]:
        for op in ops:
            args = [(a,) for a in states] if op in ('BUF', 'NOT') else itertools.product(states, repeat=2)
            for values in args:
                operands = ' '.join(values)
                answer = values[0] if op == 'BUF' else rules[mode]['tables'][op][operands]
                cases[f'LOGIC {mode} {op} {operands}'] = answer
    return cases


def logic_mastered(outputs):
    expected = foundation_cases()
    if len(outputs) != len(expected) or {r['input'] for r in outputs} != set(expected):
        return False
    return all(r['expected'] == expected[r['input']] and
               r['text'] == expected[r['input']] and
               r['termination'] == 'model_eos' for r in outputs)


def require_logic(outputs):
    if not logic_mastered(outputs):
        raise RuntimeError('Logic prerequisite failed; new material is blocked.')
