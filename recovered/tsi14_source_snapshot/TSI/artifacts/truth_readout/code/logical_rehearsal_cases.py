"""Frozen strong-Kleene reference and reproducible mixed rehearsal sampling."""
import itertools
import json
import random
import re
from pathlib import Path
from fact_answer_rubric import correct_answer
from reference_checked_runtime import verify

STATES = ('T', 'F', 'U')
GATES = ('BUF', 'NOT', 'AND', 'OR', 'NAND', 'NOR', 'XOR', 'XNOR', 'IMPLIES')


def gate(op, a, b=None):
    if a not in STATES or (b is not None and b not in STATES):
        raise ValueError('Invalid truth value')
    negate = {'T': 'F', 'F': 'T', 'U': 'U'}
    if op == 'BUF': return a
    if op == 'NOT': return negate[a]
    if b is None: raise ValueError('Missing binary operand')
    conjunction = 'F' if 'F' in (a, b) else 'T' if a == b == 'T' else 'U'
    disjunction = 'T' if 'T' in (a, b) else 'F' if a == b == 'F' else 'U'
    if op == 'AND': return conjunction
    if op == 'OR': return disjunction
    if op == 'NAND': return negate[conjunction]
    if op == 'NOR': return negate[disjunction]
    if op == 'XOR': return gate('AND', disjunction, negate[conjunction])
    if op in ('XNOR', 'EQUIV'): return negate[gate('XOR', a, b)]
    if op == 'IMPLIES': return gate('OR', negate[a], b)
    raise ValueError('Unsupported gate')


def oracle_checks():
    count = 0
    for a, b in itertools.product(('T', 'F'), repeat=2):
        x, y = a == 'T', b == 'T'
        expected = {'AND': x and y, 'OR': x or y, 'NAND': not (x and y),
                    'NOR': not (x or y), 'XOR': x != y, 'XNOR': x == y,
                    'IMPLIES': not x or y}
        for op, value in expected.items():
            assert gate(op, a, b) == ('T' if value else 'F'); count += 1
    for a, b in itertools.product(STATES, repeat=2):
        assert gate('NOT', gate('AND', a, b)) == gate('OR', gate('NOT', a), gate('NOT', b))
        assert gate('NOT', gate('OR', a, b)) == gate('AND', gate('NOT', a), gate('NOT', b))
        assert gate('EQUIV', a, b) == gate('XNOR', a, b); count += 3
    assert gate('AND', 'U', 'F') == 'F'
    assert gate('OR', 'U', 'T') == 'T'
    assert gate('XOR', 'U', 'U') == 'U'
    assert gate('IMPLIES', 'F', 'U') == 'T'
    assert gate('IMPLIES', 'U', 'F') == 'U'
    return count + 5


def grade(row, text, ended=True):
    if row['kind'] in ('gate', 'sentence'):
        value = ' '.join(text.strip().casefold().rstrip('.!').split())
        value = re.sub(r'^(?:wynik|odpowiedź|wartość logiczna)\s*:\s*', '', value)
        allowed = {'T': {'t', 'prawda', 'prawdziwe', 'to prawda', 'tak'},
                   'F': {'f', 'fałsz', 'fałszywe', 'to fałsz', 'nie'},
                   'U': {'u', 'nie wiadomo', 'nieznane', 'nieokreślone', 'brak danych'}}
        return ended and value in allowed[row['answer']]
    if row['kind'] in ('T', 'F', 'U', 'conflict'):
        return verify(row['frame'], text, ended)['correct']
    return correct_answer(row, text, ended)


def build_cases(workspace):
    rng = random.Random(231023)
    rows = []
    for op in GATES:
        operands = [(a, None) for a in STATES] if op in ('BUF', 'NOT') else list(itertools.product(STATES, repeat=2))
        for a, b in operands:
            expression = f'{op} {a}' if b is None else f'{a} {op} {b}'
            rows.append({'prompt': f'Oblicz w logice trójstanowej: {expression}.',
                         'answer': gate(op, a, b), 'kind': 'gate', 'gate': op, 'operands': [a, b]})
    assert len(rows) == 69
    formal = list(rows)
    clauses = {'BUF': 'Pada deszcz.', 'NOT': 'Nie pada deszcz.',
               'AND': 'Pada deszcz i wieje wiatr.',
               'OR': 'Co najmniej jedno jest prawdziwe: pada deszcz, wieje wiatr.',
               'NAND': 'Nie jest tak, że jednocześnie pada deszcz i wieje wiatr.',
               'NOR': 'Nie pada deszcz i nie wieje wiatr.',
               'XOR': 'Dokładnie jedno jest prawdziwe: pada deszcz, wieje wiatr.',
               'XNOR': 'Pada deszcz wtedy i tylko wtedy, gdy wieje wiatr.',
               'IMPLIES': 'Jeżeli pada deszcz, to wieje wiatr.'}
    wording = {'T': 'prawda', 'F': 'fałsz', 'U': 'nie wiadomo'}
    for op in GATES:
        for a, b in [('T', 'F'), ('U', 'T')]:
            context = f'Pada deszcz: {wording[a]}. Wieje wiatr: {wording[b]}. '
            context += 'Użyj logiki trójstanowej i implikacji materialnej. Oceń zdanie: '
            rows.append({'prompt': context + clauses[op], 'answer': gate(op, a, b),
                         'kind': 'sentence', 'gate': op, 'operands': [a, b]})
    prior = Path(workspace) / 'frozen-reference-cycle-20261023-v1'
    diag = json.loads((prior / 'report.json').read_text(encoding='utf-8'))
    for kind in ('T', 'F', 'U', 'conflict'):
        item = rng.choice([r for r in diag['outputs'] if r['kind'] == kind])
        rows.append({'prompt': item['prompt'], 'answer': {'T': 'Prawda.', 'F': 'Fałsz.', 'U': 'Nie wiadomo.', 'conflict': 'Dane są sprzeczne.'}[kind],
                     'kind': kind, 'frame': item['frame']})
    ownership = [r for r in diag['outputs'] if r['kind'] == 'relations' and r['frame']['query']['kind'] == 'color']
    timing = [r for r in diag['outputs'] if r['kind'] == 'relations' and r['frame']['query']['kind'] != 'color']
    from logic_reference import resolve
    for item in rng.sample(ownership, 2) + rng.sample(timing, 2):
        rows.append({'prompt': item['prompt'], 'answer': resolve(item['frame'])['answer'], 'kind': 'relations', 'frame': item['frame']})
    swaps = json.loads((prior / 'source-role-swap.json').read_text(encoding='utf-8'))['outputs']
    for item in rng.sample(swaps, 4):
        rows.append({'prompt': item['prompt'], 'answer': item['answer'], 'kind': 'sources'})
    teach = []
    for op in GATES:
        for result in STATES:
            teach.append(rng.choice([r for r in formal if r['gate'] == op and r['answer'] == result]))
        teach.append(rng.choice([r for r in rows if r['kind'] == 'sentence' and r['gate'] == op]))
    teach += [r for r in rows if r['kind'] not in ('gate', 'sentence')]
    rng.shuffle(teach)
    assert len(rows) == 99 and len(teach) == 48
    assert len({r['prompt'] for r in rows}) == len(rows)
    return rows, teach
