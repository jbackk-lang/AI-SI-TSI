"""Rule hints and bounded verification; never substitutes oracle text for neural output."""
from logical_rehearsal_cases import grade
from frozen_gate_reference import reference_input

RULE_HINTS = {
 'BUF': 'Powtórzenie zachowuje wartość zdania, także gdy jest ona nieznana.',
 'NOT': 'Negacja zamienia prawdę z fałszem; nieznane pozostaje nieznane.',
 'AND': 'Koniunkcja jest fałszywa, gdy choć jeden składnik jest fałszywy; prawdziwa, gdy oba są prawdziwe; w pozostałych przypadkach nieznana.',
 'OR': 'Alternatywa jest prawdziwa, gdy choć jeden składnik jest prawdziwy; fałszywa, gdy oba są fałszywe; w pozostałych przypadkach nieznana.',
 'NAND': 'NAND jest negacją koniunkcji. Najpierw oceń koniunkcję, potem zaneguj wynik.',
 'NOR': 'NOR jest negacją alternatywy. Najpierw oceń alternatywę, potem zaneguj wynik.',
 'XOR': 'XOR jest prawdziwe dla różnych znanych wartości, fałszywe dla jednakowych znanych wartości, a nieznane, gdy choć jedna wartość jest nieznana.',
 'XNOR': 'Równoważność jest negacją XOR: prawda dla jednakowych znanych wartości, fałsz dla różnych znanych wartości, nieznane przy niewiadomej.',
 'IMPLIES': 'Implikację materialną oceniaj jako: nie A lub B. Jest fałszywa dla prawdziwego A i fałszywego B; fałszywe A lub prawdziwe B wystarcza do prawdy.'}

def hinted_prompt(text, reference):
    return text + '\nPodpowiedź logiczna: ' + RULE_HINTS[reference['gate']]

class VerifiedGateRuntime:
    def __init__(self, runtime): self.runtime = runtime
    def answer(self, text, reference, max_revisions=1):
        if max_revisions not in (0, 1, 2): raise ValueError('Bounded revisions required')
        _, evidence = reference_input(text, reference)
        prompt = hinted_prompt(text, reference)
        attempts = []
        for revision in range(max_revisions + 1):
            out = self.runtime.answer(prompt, gate_reference=reference, max_new_tokens=8)
            correct = bool(grade({'kind': 'gate', 'answer': evidence['value']}, out['text'], out['ended_with_eos']))
            attempts.append({'generated': out['text'], 'correct': correct, 'ended_with_eos': out['ended_with_eos']})
            if correct: break
            prompt = hinted_prompt(text + ' Moja poprzednia odpowiedź: ' + out['text'] + '. Zweryfikuj ją ze źródłem i podaj poprawny wynik T, F albo U.', reference)
        return {'text': out['text'], 'verified': correct, 'attempts': attempts,
                'logical_hint': RULE_HINTS[reference['gate']], 'oracle_replaced_output': False,
                'scope': 'Explicit structured logical reference only; verification is an external controller, not a learned decision to check.'}
