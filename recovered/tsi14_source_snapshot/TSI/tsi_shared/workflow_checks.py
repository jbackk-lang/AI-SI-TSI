"""Independent input/result checks for exact relations and source evidence."""
from fractions import Fraction
from .evidence import checked


def linear_check(request, response):
    result = response.get('result', {})
    if result.get('status') != 'solved':
        return {'passed':False, 'reason':result.get('status', response.get('status', 'no_result'))}
    slots = request['slots']
    values = result.get('values', {})
    expected = {v['id']:v['unit'] for v in slots['variables']}
    if set(values) != set(expected) or any(values[k]['unit'] != unit for k,unit in expected.items()):
        return {'passed':False, 'reason':'variable_or_unit_mismatch'}
    numbers = {name:Fraction(row['exact']) for name,row in values.items()}
    residuals = [sum(Fraction(value)*numbers[name] for name,value in row['coefficients'].items()) - Fraction(row['rhs']) for row in slots['relations']]
    return {'passed':all(value==0 for value in residuals), 'reason':'independent_substitution',
            'residuals':[str(value) for value in residuals]}


def evidence_check(request, response):
    facts, query = checked(request['slots'])
    matching = [f for f in facts if all(f[k]==query[k] for k in ('entity','relation','value','scope'))]
    signs = {f['positive'] for f in matching}
    reason = 'supported' if signs=={True} else 'refuted' if signs=={False} else 'conflict' if len(signs)==2 else 'missing'
    state = {'supported':'T', 'refuted':'F', 'conflict':'U', 'missing':'U'}[reason]
    result = response.get('result', {})
    return {'passed':result.get('reason')==reason and result.get('state')==state and result.get('evidence')==matching,
            'reason':'independent_source_comparison', 'source_count':len(matching)}


DEFAULT_CHECKS = {'linear_exact':linear_check, 'source_evidence':evidence_check}
from .goal_tools import math_check,signal_check,budget_check
DEFAULT_CHECKS.update(math_goal=math_check,signal_window=signal_check,budget_draft=budget_check)
