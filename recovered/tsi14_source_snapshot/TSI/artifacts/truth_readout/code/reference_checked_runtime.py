"""Bounded automatic verification and neural revision against frozen explicit facts."""
import copy
import hashlib
import json
from logic_reference import resolve, evaluate_claim
from fact_answer_rubric import correct_answer


def verify(frame, text, ended):
    if 'claim_value' in frame:
        ref = evaluate_claim(frame, frame['claim_value'])
        label = 'conflict' if ref['consistency'] == 'F' else ref['truth']
    else:
        ref = resolve(frame)
        if ref['state'] == 'T':
            return {**ref, 'correct': correct_answer({'answer': ref['answer']}, text, ended)}
        label = 'conflict' if ref['state'] == 'F' else 'U'
    forms = {'T': {'t', 'prawda', 'to prawda', 'tak'}, 'F': {'f', 'fałsz', 'to fałsz', 'nie'},
             'U': {'u', 'nie wiadomo', 'brakuje danych', 'brak danych'},
             'conflict': {'dane są sprzeczne', 'sprzeczne dane', 'sprzeczność'}}
    normalized = ' '.join(text.strip().rstrip('.!').casefold().split())
    ok = ended and normalized in forms[label]
    if label in ('T', 'F'):
        actual = resolve(frame)
        ok = ok or (actual['state'] == 'T' and
                    correct_answer({'answer': actual['answer']}, text, ended))
    return {**ref, 'expected_class': label, 'correct': bool(ok)}


class ReferenceCheckedRuntime:
    def __init__(self, runtime, weight_guard):
        self.runtime = runtime
        self.weight_guard = weight_guard

    def answer(self, prompt, frame, max_revisions=1):
        if max_revisions not in (0, 1, 2):
            raise ValueError('Revision budget must be 0, 1 or 2')
        # Each request keeps its own factual reference, including throughout revision.
        fixed = copy.deepcopy(frame)
        digest = hashlib.sha256(json.dumps(fixed, sort_keys=True).encode()).hexdigest()
        attempts = []
        current_prompt = prompt
        for attempt in range(max_revisions + 1):
            self.weight_guard.verify()
            answer = self.runtime.answer(current_prompt, max_new_tokens=100)
            evaluation = verify(fixed, answer['text'], answer['ended_with_eos'])
            attempts.append({'attempt': attempt, 'prompt': current_prompt,
                             'generated': answer['text'], 'evaluation': evaluation})
            self.weight_guard.verify()
            assert digest == hashlib.sha256(json.dumps(fixed, sort_keys=True).encode()).hexdigest()
            if evaluation['correct']:
                break
            if 'claim_value' in fixed:
                hint = 'Porównaj twierdzenie z faktami. Odróżnij prawdę, fałsz, brak danych i sprzeczność.'
            elif fixed['query']['kind'] == 'color':
                hint = 'Sprawdź osobę wskazaną w pytaniu. Nie przypisuj jej koloru innej osoby.'
            else:
                hint = 'Sprawdź, czy pytanie dotyczy poprzedniej czy aktualnej godziny.'
            # The reference answer is deliberately not included in feedback.
            current_prompt = prompt + '\nKontrola: odpowiedź nie została potwierdzona. ' + hint + '\nSprawdź i odpowiedz ponownie.'
        return {'text': attempts[-1]['generated'], 'verified': attempts[-1]['evaluation']['correct'],
                'attempts': attempts, 'reference_sha256': digest,
                'reference_replaced_model_output': False,
                'status': 'verified' if attempts[-1]['evaluation']['correct'] else 'unverified'}
