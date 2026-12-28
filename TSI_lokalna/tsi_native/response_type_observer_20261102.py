"""Scoped ternary compatibility; observation only, never an answer gate.

Inputs are independently identified acts/topics. This module does not infer
them from the first word or turn an unknown label into a negative verdict.
"""
STATES={'T','F','U'}

def agreement(expected,actual):
    if expected is None or actual is None:return 'U'
    return 'T' if expected==actual else 'F'

def conjunction(left,right):
    if left not in STATES or right not in STATES:raise ValueError('Expected T/F/U')
    if 'F' in (left,right):return 'F'
    return 'T' if left==right=='T' else 'U'

def observe(expected_type,actual_type,expected_topic=None,actual_topic=None,*,
            factual_assertion=False,evidence_state=None,syntax_state=None):
    if evidence_state is not None and evidence_state not in STATES:raise ValueError('Invalid evidence state')
    if syntax_state is not None and syntax_state not in STATES:raise ValueError('Invalid syntax state')
    kind=agreement(expected_type,actual_type)
    topic=agreement(expected_topic,actual_topic) if expected_topic is not None else 'T'
    return dict(schema='tsi.response_scope_observation/1',
        type_compatibility=dict(state=kind,expected=expected_type,actual=actual_type),
        topic_compatibility=dict(state=topic,expected=expected_topic,actual=actual_topic),
        request_compatibility=conjunction(kind,topic),
        evidence=dict(applies=factual_assertion,state=(evidence_state or 'U') if factual_assertion else None),
        syntax=dict(applies=syntax_state is not None,state=syntax_state),
        observation_only=True,response_replaced=False,response_rejected=False)
