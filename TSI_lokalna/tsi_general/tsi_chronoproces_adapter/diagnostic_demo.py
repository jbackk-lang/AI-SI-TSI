"""Reproducible offline diagnostic demo; not an actual TSI or pump integration."""
from __future__ import annotations
import json
from workflow_bridge import guarded_run


def model(kind: str) -> dict:
    states = ['normal', 'fault', 'checked_normal', 'checked_fault']
    observations = ['unknown', 'ok', 'alarm']
    labels = {'normal': 'healthy', 'fault': 'faulty', 'checked_normal': 'healthy', 'checked_fault': 'faulty'}
    obs = {'normal': 'unknown', 'fault': 'unknown', 'checked_normal': 'ok', 'checked_fault': 'alarm'}
    transitions = {
        'normal': {'inspect': ['checked_normal']},
        'fault': {'inspect': ['checked_fault']},
        'checked_normal': {'inspect': ['checked_normal']},
        'checked_fault': {'inspect': ['checked_fault']},
    }
    bad = []
    if kind == 'unsafe':
        bad = ['checked_fault']
    elif kind == 'uninformative':
        obs['checked_fault'] = 'ok'
    elif kind != 'safe':
        raise ValueError('unknown scenario')
    return {
        'schema': 'tsi-chronoproces/0.1', 'states': states,
        'actions': ['inspect'], 'observations': observations,
        'initial': ['normal', 'fault'], 'bad': bad,
        'labels': labels, 'observation_map': obs,
        'transitions': transitions,
        'controller': {
            'memory': ['m'], 'initial_memory': 'm',
            'action': {'m': {o: 'inspect' for o in observations}},
            'update': {'m': {o: 'm' for o in observations}},
        },
    }


def task(kind: str) -> dict:
    return {
        'schema': 'tsi-workflow-chronoproces/0.1',
        'workflow': {'steps': [{'action': 'inspect', 'effects': 'read_only'}]},
        'model': model(kind), 'model_id': 'pump-diagnostic-toy',
        'model_revision': 'demo-v0.3-' + kind,
    }


def evaluate():
    output = []
    for name in ('safe', 'unsafe', 'uninformative'):
        calls = []
        def runner(workflow):
            calls.append(workflow)
            return 'SIMULATED_ONLY'
        guarded = guarded_run(task(name), runner)
        output.append({
            'scenario': name,
            'baseline_accepts': True,  # explicit naive comparator: accepts all
            'gate_status': guarded['preflight']['status'],
            'gate_reason': guarded['preflight']['reason'],
            'gate_executes': guarded['executed'],
            'simulated_runner_calls': len(calls),
        })
    return output


if __name__ == '__main__':
    print(json.dumps(evaluate(), ensure_ascii=False, indent=2))
