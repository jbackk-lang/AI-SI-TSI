"""Evidence state -> explicit grammatical plan -> native neural plan execution.

This is constrained generation, not free conversation. Expected test answers
are never supplied to this module. A rejected neural output is not repaired by
substituting the reference rendering.
"""
from state_first_generator_20261101 import plan
from tsi_rebuild_20261028.response_planner import ResponsePlanner
from tsi_rebuild_20261028.output_constructor import OutputConstructor
from tsi_rebuild_20261028.plan_decoder import prepare


def sentence_plan(state, language='pl'):
    en = language == 'en'
    status = state['status']
    if status == 'supported':
        clauses = [(('The value of “' if en else 'Wartość pola „') + f['label'] + ('”' if en else '”'),
                    'is' if en else 'wynosi', f['value']) for f in state['selected']]
    elif status == 'conflicting_data':
        clauses = [('The supplied values' if en else 'Podane wartości',
                    'require' if en else 'wymagają',
                    'clarification: ' if en else 'uzgodnienia: ')]
        clauses[0] = (*clauses[0][:2], clauses[0][2] + '; '.join(
            f['label'] + ': ' + ' / '.join(f['values']) for f in state['conflicts']))
    else:
        clauses = [('I', 'cannot confirm', 'the answer from these data') if en else
                   ('Odczyt', 'nie potwierdził', 'odpowiedzi na podstawie tych danych')]
    data, roles, groups = {}, {}, []
    for i, clause in enumerate(clauses):
        fields = []
        for role, value in zip(('subject', 'predicate', 'object'), clause):
            name = f'{i}_{role}'
            data[name] = value
            roles[name] = role
            fields.append(name)
        groups.append(dict(fields=fields, connector='' if i == 0 else '. '))
    planned = ResponsePlanner().build(data, dict(roles=roles, groups=groups))
    if planned['status'] != 'planned':
        raise ValueError('Sentence plan incomplete')
    return data, planned


def reply(model, question, context, language='pl'):
    if language not in ('pl', 'en'):
        raise ValueError('Unsupported response language')
    state = plan(model, question, context)
    data, planned = sentence_plan(state, language)
    constructor = OutputConstructor()
    source, matrix = constructor.compile(data, planned['steps'])
    try:
        item = prepare(source, matrix, max_context=model.config['max_context'])
    except ValueError:
        return dict(status='needs_windowing', answer='', evidence_state=state,
                    output_verified=False, truncated=False)
    # No training target and no cursor hint. The network must emit the plan.
    generated = model.generate_plan([item], hint_strength=0.)[0]
    reference = constructor(source, matrix)
    expected = bytes(v - 4 for v in reference[:-1].tolist()).decode('utf-8')
    verified = generated['plan_complete'] and generated['utf8_valid'] and generated['text'] == expected
    return dict(status='grounded_answer' if verified and state['status'] == 'supported' else
                       'needs_clarification' if verified else 'generation_error',
                answer=generated['text'] if verified else '',
                rejected_neural_text=None if verified else generated['text'],
                answer_language=language, evidence_state=state,
                output_verified=bool(verified), generation_method='native_neural_plan_execution',
                reference_substituted=False, free_conversation=False,
                plan_id=planned['plan_id'])
