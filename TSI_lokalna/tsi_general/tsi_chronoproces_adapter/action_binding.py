"""Conservative action binding for an OFFLINE, read-only WorkflowRunner-style plan.

This checks declared syntactic correspondence, NOT real-world transition fidelity.
"""
from __future__ import annotations
from typing import Any
from workflow_bridge import preflight, _digest


def bound_preflight(task: dict[str, Any], binding: dict[str, Any], max_beliefs: int = 10000) -> dict[str, Any]:
    """Only accept a single read-only workflow action with an exact action binding.

    Multiple steps need a product model of plan position and controller state;
    they are deliberately not supported here.
    """
    try:
        if not isinstance(task, dict) or not isinstance(binding, dict):
            raise ValueError('task and binding must be objects')
        if set(binding) != {'schema', 'workflow_action', 'model_action', 'effect'}:
            raise ValueError('binding fields differ from exact schema')
        if binding['schema'] != 'tsi-chronoproces-action-binding/0.1':
            raise ValueError('unsupported binding schema')
        action = binding['workflow_action']
        model_action = binding['model_action']
        if not isinstance(action, str) or not action or not isinstance(model_action, str) or not model_action:
            raise ValueError('action identifiers must be nonempty strings')
        if binding['effect'] != 'read_only':
            raise ValueError('only read_only effects allowed')
        workflow = task['workflow']
        if not isinstance(workflow, dict) or set(workflow) != {'steps'}:
            raise ValueError('unsupported workflow structure')
        steps = workflow['steps']
        if not isinstance(steps, list) or len(steps) != 1:
            raise ValueError('only one-step plans supported')
        step = steps[0]
        if not isinstance(step, dict) or set(step) != {'action', 'effects'}:
            raise ValueError('unsupported step fields')
        if step['action'] != action or step['effects'] != 'read_only':
            raise ValueError('step does not match binding')
        model = task['model']
        if model['actions'] != [model_action]:
            raise ValueError('model must have exactly the bound action')
        ctl = model['controller']
        if any(v != model_action for row in ctl['action'].values() for v in row.values()):
            raise ValueError('controller action does not match workflow action')
        # No arbitrary user-provided callable can be proved to implement this model.
        # This stage therefore authorizes *simulation only*.
        binding_hash = _digest(binding)
    except (KeyError, TypeError, ValueError, AttributeError) as exc:
        return {'status': 'UNVERIFIED', 'reason': 'ACTION_BINDING_INVALID', 'detail': str(exc)}
    verdict = preflight(task, max_beliefs=max_beliefs)
    return {**verdict, 'binding_sha256': binding_hash,
            'execution_scope': 'SIMULATION_ONLY',
            'binding_limit': 'syntactic mapping only; no demonstrated real-world correspondence'}


def simulated_bound_run(task: dict[str, Any], binding: dict[str, Any], max_beliefs: int = 10000) -> dict[str, Any]:
    """Return a simulated admission decision; never invoke a production runner."""
    verdict = bound_preflight(task, binding, max_beliefs=max_beliefs)
    return {'simulated_admission': verdict['status'] == 'VERIFIED',
            'executed': False, 'preflight': verdict}
