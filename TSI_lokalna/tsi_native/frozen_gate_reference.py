"""Immutable truth-matrix evidence supplied to encoders, never output substitution."""
from types import MappingProxyType
import hashlib
import json
from logical_rehearsal_cases import gate, GATES, STATES

TABLES = MappingProxyType({op: tuple(tuple(gate(op, a, b) for b in STATES) for a in STATES)
                          for op in GATES})
TABLE_SHA256 = hashlib.sha256(json.dumps(dict(TABLES), sort_keys=True).encode()).hexdigest()


def reference_input(text, reference):
    if reference is None:
        return text, None
    op = reference['gate']; a, b = reference['operands']
    source = reference.get('source_id', 1)
    if op not in TABLES or a not in STATES or source not in (1, 2):
        raise ValueError('Invalid logical reference')
    if b is None:
        if op not in ('BUF', 'NOT'): raise ValueError('Missing binary argument')
        b_index = 0
    else:
        if b not in STATES: raise ValueError('Invalid right argument')
        b_index = STATES.index(b)
    value = TABLES[op][STATES.index(a)][b_index]
    expression = f'{op} {a}' if b is None else f'{a} {op} {b}'
    evidence = f'\nŹródło [S{source}]: Zamrożona tablica prawdy. {expression}. Wynik reguły: {value}.'
    augmented = text + evidence
    return augmented, {'gate': op, 'operands': [a, b], 'value': value, 'source_id': source,
                       'table_sha256': TABLE_SHA256, 'encoder_evidence_only': True}
