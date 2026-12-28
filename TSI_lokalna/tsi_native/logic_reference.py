"""Deterministic reference over explicit facts, for teaching and verification.

This module does not interpret arbitrary language or generate model responses.
T: a unique supported answer; F: conflicting facts; U: insufficient information.
"""


def resolve(frame):
    facts = frame.get('facts', [])
    query = frame.get('query', {})
    kind = query.get('kind')
    if kind == 'color':
        selected = [(i, f) for i, f in enumerate(facts)
                    if f.get('kind') == 'color' and f.get('owner') == query.get('owner')]
        values = {f['value'] for _, f in selected}
        if not values:
            return {'state': 'U', 'answer': None, 'reason': 'missing owner/color fact', 'proof': []}
        if len(values) != 1:
            return {'state': 'F', 'answer': None, 'reason': 'conflicting colors without an explicit update',
                    'proof': [i for i, _ in selected]}
        value = next(iter(values))
        return {'state': 'T', 'answer': f"Plecak {query['owner']} jest {value}.",
                'proof': [i for i, _ in selected], 'value': value}
    if kind in ('current_time', 'previous_time'):
        events = [(i, f) for i, f in enumerate(facts) if f.get('kind') == 'time_event']
        needed = 2 if kind == 'previous_time' else 1
        if len(events) < needed:
            return {'state': 'U', 'answer': None, 'reason': 'missing time event', 'proof': []}
        i, fact = events[-needed]
        prefix = 'Poprzednia godzina to' if needed == 2 else 'Spotkanie jest o'
        return {'state': 'T', 'answer': f"{prefix} {fact['value']}.", 'value': fact['value'],
                'proof': [i], 'ordered_events': [j for j, _ in events]}
    return {'state': 'U', 'answer': None, 'reason': 'unsupported query', 'proof': []}


def check_answer(frame, text, ended=True):
    from fact_answer_rubric import correct_answer
    reference = resolve(frame)
    return {**reference, 'generated': text,
            'correct': reference['state'] == 'T' and
                       correct_answer({'answer': reference['answer']}, text, ended)}


def evaluate_claim(frame, value):
    """Keep truth of a claim separate from consistency of its supporting facts."""
    result = resolve(frame)
    if result['state'] == 'F':
        return {'truth': 'U', 'consistency': 'F', 'reason': 'conflicting evidence',
                'proof': result['proof']}
    if result['state'] == 'U':
        return {'truth': 'U', 'consistency': 'T', 'reason': 'missing evidence', 'proof': []}
    return {'truth': 'T' if result['value'] == value else 'F', 'consistency': 'T',
            'reason': 'comparison with supported value', 'proof': result['proof']}
