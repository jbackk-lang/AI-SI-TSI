"""Fail-closed preflight boundary for a TSI-style workflow runner.

This is a protocol adapter, NOT a modification of Belzi's WorkflowRunner.
"""
from __future__ import annotations
import hashlib
import json
from typing import Any, Callable
from adapter import verify


def _digest(value: Any) -> str:
    return hashlib.sha256(json.dumps(value, sort_keys=True, ensure_ascii=False,
                                   separators=(',', ':'), allow_nan=False).encode('utf-8')).hexdigest()


def preflight(task: dict[str, Any], max_beliefs: int = 10000) -> dict[str, Any]:
    """Check a declared model/controller; bind decision to exact workflow/model bytes."""
    try:
        if not isinstance(task, dict) or task.get('schema') != 'tsi-workflow-chronoproces/0.1':
            raise ValueError('unsupported workflow schema')
        if set(task) != {'schema', 'workflow', 'model', 'model_id', 'model_revision'}:
            raise ValueError('required or unknown task fields')
        if not isinstance(task['workflow'], dict) or not task['workflow']:
            raise ValueError('workflow must be a nonempty object')
        for name in ('model_id', 'model_revision'):
            if not isinstance(task[name], str) or not task[name].strip():
                raise ValueError(f'{name} must be nonempty')
        # The model is supplied explicitly. This adapter cannot establish that it
        # faithfully represents the real world or a neural network's behaviour.
        model_hash = _digest(task['model'])
        workflow_hash = _digest(task['workflow'])
        result = verify(task['model'], max_beliefs=max_beliefs)
    except (ValueError, TypeError, KeyError, OverflowError) as exc:
        return {'status': 'UNVERIFIED', 'reason': 'INVALID_WORKFLOW_CONTRACT', 'detail': str(exc)}
    return {'status': result['status'], 'reason': result['reason'],
            'model_id': task['model_id'], 'model_revision': task['model_revision'],
            'model_sha256': model_hash, 'workflow_sha256': workflow_hash,
            'checker': 'finite-fixed-controller-enumerator/0.1',
            'checker_result': result,
            'limitation': 'no proof of correspondence between workflow and model'}


def guarded_run(task: dict[str, Any], runner: Callable[[dict[str, Any]], Any],
                max_beliefs: int = 10000) -> dict[str, Any]:
    """Invoke a caller-provided runner only after preflight VERIFIED.

    The runner must separately enforce its own authorization and step verifiers.
    No claim is made that the workflow's effects are covered by the abstract model.
    """
    verdict = preflight(task, max_beliefs=max_beliefs)
    if verdict['status'] != 'VERIFIED':
        return {'executed': False, 'preflight': verdict}
    # Check task hasn't changed since verification (including custom runner wrappers).
    try:
        if (_digest(task['model']) != verdict['model_sha256'] or
                _digest(task['workflow']) != verdict['workflow_sha256']):
            return {'executed': False, 'preflight': {'status': 'UNVERIFIED', 'reason': 'INPUT_CHANGED'}}
    except (ValueError, TypeError, KeyError):
        return {'executed': False, 'preflight': {'status': 'UNVERIFIED', 'reason': 'INPUT_CHANGED'}}
    try:
        value = runner(task['workflow'])
    except Exception as exc:
        return {'executed': True, 'preflight': verdict, 'runner_status': 'ERROR',
                'error_type': type(exc).__name__}
    return {'executed': True, 'preflight': verdict, 'runner_status': 'RETURNED', 'result': value}
