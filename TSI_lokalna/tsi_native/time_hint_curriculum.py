"""Explicitly balanced temporal-role teaching, with a separate unhinted test."""
from collections import Counter
from logic_reference import resolve

TRAIN_PAIRS = ((9, 19), (8, 18), (11, 14), (10, 20), (23, 1))
TEST_PAIRS = ((9, 14), (8, 19), (10, 11), (7, 13))


def row(old, new, role, hint=False, held=False):
    frame = {'facts': [{'kind': 'time_event', 'value': old},
                       {'kind': 'time_event', 'value': new}],
             'query': {'kind': role}}
    answer = resolve(frame)
    if held:
        text = f'Pierwotnie spotkanie miało być o {old}. Następnie przełożono je na {new}. Ola ma niebieski plecak.'
    else:
        text = f'Spotkanie było zaplanowane na {old}, ale zmieniono godzinę na {new}. Ola ma niebieski plecak.'
    if hint:
        text += f' Podpowiedź: {old} to poprzednia godzina, a {new} to godzina aktualna po zmianie.'
    text += ' O której jest teraz spotkanie?' if role == 'current_time' else ' O której spotkanie było zaplanowane poprzednio?'
    return {'prompt': text, 'answer': answer['answer'], 'kind': 'fact', 'frame': frame,
            'old': old, 'new': new, 'role': role, 'hint': hint, 'held': held}


def build():
    batches = []
    for old, new in TRAIN_PAIRS:
        for hint in (True, False):
            batches.append([row(a, b, role, hint) for a, b in ((old, new), (new, old))
                            for role in ('current_time', 'previous_time')])
    test = [row(a, b, role, held=True) for old, new in TEST_PAIRS
            for a, b in ((old, new), (new, old))
            for role in ('current_time', 'previous_time')]
    train = [r for batch in batches for r in batch]
    frequencies = Counter(resolve(r['frame'])['value'] for r in train)
    assert len(train) == 40 and len(test) == 16
    assert len(set(frequencies.values())) == 1
    assert Counter(r['hint'] for r in train) == {True: 20, False: 20}
    assert Counter(r['role'] for r in train) == {'current_time': 20, 'previous_time': 20}
    assert not {r['prompt'] for r in train}.intersection(r['prompt'] for r in test)
    assert not {tuple(sorted(p)) for p in TRAIN_PAIRS}.intersection(tuple(sorted(p)) for p in TEST_PAIRS)
    for batch in batches:
        assert len(set(Counter(resolve(r['frame'])['value'] for r in batch).values())) == 1
        assert Counter(r['role'] for r in batch) == {'current_time': 2, 'previous_time': 2}
    return {'batches': batches, 'training': train, 'test': test,
            'audit': {'training_count': len(train), 'test_count': len(test),
                      'target_frequencies': dict(frequencies), 'balanced_roles': True,
                      'balanced_inverse_pairs_every_batch': True, 'balanced_hint_exposure': True,
                      'test_has_no_hints': True, 'test_pairs_disjoint': True}}
