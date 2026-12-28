"""Verified teachers: exact arithmetic and sourced Polish morphology.

Demonstrations include reasoning. Apprentice inputs contain the problem and
reference knowledge, not the problem's solved numeric result. No weight updates.
"""
import json
from pathlib import Path
from tsi_clean_math import ExactArithmetic
from tsi_native_morphology import NativeMorphology

ROOT = Path(__file__).resolve().parent


class MathematicsTeacher:
    def __init__(self):
        self.solver = ExactArithmetic()

    def lesson(self, before, change, operator):
        if operator not in ('+', '-'):
            return dict(status='needs_meaning', missing_fields=['operation_meaning'])
        missing = [k for k, v in [('initial_quantity', before), ('change_quantity', change)] if v is None]
        if missing:
            return dict(status='needs_values', missing_fields=missing)
        if type(before) is not int or type(change) is not int or not 0 <= before <= 10 or not 0 <= change <= 10:
            raise ValueError('This teacher stage uses integer quantities 0..10')
        expression = f'{before}{operator}{change}'
        result = self.solver.calculate(expression)
        value = result['numerator']
        if value < 0 or value > 10:
            return dict(status='outside_current_stage', expression=expression,
                        missing_fields=[], result_is_known=True)
        action = 'dodaj' if operator == '+' else 'odejmij'
        problem = f'Do {before} dodaj {change}.' if operator == '+' else f'Odejmij {change} od {before}.'
        reference = dict(temat='matematyka', grupa='działania', nazwa=action,
                         operator=operator, role={'poczatkowa': 'od czego/do czego', 'zmiana': 'ile'})
        prompt = 'MATEMATYKA\n'+problem+'\nSLOWO '+action+'\nSYMBOL '+operator
        objects_before = ['●'] * before
        objects_after = objects_before + ['●'] * change if operator == '+' else objects_before[:before-change]
        assert len(objects_after) == value
        return dict(status='ready', task='operator', text=prompt+'\nPODAJ SYMBOL', answer=operator,
                    problem=problem, reference=reference, roles=dict(initial_quantity=before, change_quantity=change),
                    symbolic_program=expression, source='ExactArithmetic/Fraction',
                    demonstration=dict(before=objects_before, action=action, change=['●']*change,
                                       after=objects_after, steps=result['trace'], result=result['text']),
                    solved_result_in_apprentice_input=False)

    def grade_program(self, lesson, predicted_operator, predicted_initial, predicted_change):
        if lesson.get('status') != 'ready':
            raise ValueError('Cannot grade an incomplete problem')
        roles = lesson['roles']
        correct = (predicted_operator == lesson['answer'] and
                   predicted_initial == roles['initial_quantity'] and
                   predicted_change == roles['change_quantity'])
        return dict(passed=correct, checks_operation_and_roles=True,
                    numeric_coincidence_is_not_sufficient=True)


class LanguageTeacher:
    def __init__(self):
        config = json.loads((ROOT/'data/native_lexical_sources.json').read_text(encoding='utf-8'))
        self.morphology = NativeMorphology(config['morphology_runtime'])

    def lesson(self, form):
        rows = [r for r in self.morphology.lookup(form) if r.get('known')]
        lemmas = sorted({r['lemma'] for r in rows})
        if not rows:
            return dict(status='needs_meaning', word=form, missing_fields=['meaning', 'topic'])
        if len(lemmas) != 1:
            return dict(status='needs_context', word=form, candidates=lemmas, missing_fields=['context'])
        reference = dict(temat='język polski', grupa='odmiana', forma=form, lemat=lemmas[0],
                         rodzaje=sorted({r['pos'] for r in rows}))
        text = 'JEZYK\nFORMA '+form+'\nLEMAT '+lemmas[0]+'\nPODAJ LEMAT'
        return dict(status='ready', task='lemma', text=text, answer=lemmas[0], source='Morfeusz/SGJP',
                    evidence=rows, reference=reference, reference_lookup_used=True, ambiguity_not_guessed=True)


def build():
    math, language = MathematicsTeacher(), LanguageTeacher()
    train = [math.lesson(a,b,op) for a,b in [(2,1),(3,1),(4,2)] for op in ('+','-')]
    train += [language.lesson(w) for w in ['dwóch','trzech','jedną']]
    dev = [math.lesson(a,b,op) for a,b in [(5,1),(4,1)] for op in ('+','-')]
    dev += [language.lesson(w) for w in ['dwiema','trzema','jednej']]
    assert all(r['status']=='ready' for r in train+dev)
    assert not {r['text'] for r in train}.intersection(r['text'] for r in dev)
    assert language.lesson('jednego')['status']=='needs_context'
    assert math.lesson(None,1,'-')['missing_fields']==['initial_quantity']
    assert math.lesson(3,None,'-')['missing_fields']==['change_quantity']
    assert math.lesson(1,3,'-')['status']=='outside_current_stage'
    assert not math.grade_program(math.lesson(3,1,'+'),'+',1,3)['passed']
    assert math.grade_program(math.lesson(3,1,'-'),'-',3,1)['passed']
    return dict(schema='tsi.two-teachers/1', train=train, dev=dev,
                teacher_sources=['ExactArithmetic/Fraction','Morfeusz/SGJP'],
                one_weight_writer_required=True, weights_trained=False,
                missing_data_is_not_logical_U=True,
                assessment_policy='Math checks operation and operand roles; language retains ambiguity.')


if __name__=='__main__':
    result=build()
    path=ROOT/'data/two_teachers_20261028.json'
    path.write_text(json.dumps(result, ensure_ascii=False, indent=2),encoding='utf-8')
    print(json.dumps(dict(path=path.name,train=len(result['train']),dev=len(result['dev']),
                         teacher_checks_passed=True,weights_trained=False),ensure_ascii=False))
