"""Finite, exact TSI <-> Chronoproces safety/diagnosis adapter (stdlib only).

Research prototype, not a verifier of arbitrary TSI neural output or LRAT proofs.
"""
from __future__ import annotations
from dataclasses import dataclass
from collections import deque
from typing import Any
import json

class ContractError(ValueError):
    pass

@dataclass(frozen=True)
class Model:
    states: frozenset[str]
    actions: tuple[str, ...]
    observations: tuple[str, ...]
    initial: frozenset[str]
    bad: frozenset[str]
    labels: dict[str, str]
    transitions: dict[tuple[str, str], frozenset[str]]
    obs: dict[str, str]


def _strings(v: Any, name: str, nonempty=True) -> tuple[str, ...]:
    if not isinstance(v, list) or (nonempty and not v) or any(not isinstance(x, str) or not x for x in v) or len(set(v)) != len(v):
        raise ContractError(f'{name}: expected unique nonempty strings')
    return tuple(v)


def parse_model(packet: dict[str, Any]) -> Model:
    if not isinstance(packet, dict) or packet.get('schema') != 'tsi-chronoproces/0.1':
        raise ContractError('unsupported schema')
    s = frozenset(_strings(packet.get('states'), 'states'))
    a = _strings(packet.get('actions'), 'actions')
    o = _strings(packet.get('observations'), 'observations')
    init = frozenset(_strings(packet.get('initial'), 'initial'))
    bad = frozenset(_strings(packet.get('bad', []), 'bad', False))
    if not init <= s or not bad <= s:
        raise ContractError('initial/bad outside states')
    labels = packet.get('labels')
    obs = packet.get('observation_map')
    trans = packet.get('transitions')
    if not isinstance(labels, dict) or set(labels) != s or any(not isinstance(x, str) or not x for x in labels.values()):
        raise ContractError('each state requires a nonempty diagnosis label')
    if not isinstance(obs, dict) or set(obs) != s or any(x not in o for x in obs.values()):
        raise ContractError('each state requires a valid observation')
    if not isinstance(trans, dict) or set(trans) != s:
        raise ContractError('transition table must cover all states')
    edges = {}
    for x in s:
        row = trans[x]
        if not isinstance(row, dict) or set(row) != set(a):
            raise ContractError('transition table must cover all state/action pairs')
        for act in a:
            dest = frozenset(_strings(row[act], f'transitions[{x}][{act}]'))
            if not dest <= s:
                raise ContractError('transition destination outside states')
            edges[x, act] = dest
    return Model(s, a, o, init, bad, labels, edges, obs)


def verify(packet: dict[str, Any], max_beliefs: int = 10000) -> dict[str, Any]:
    """Check universal safety and eventual diagnosis for a FIXED observation-memory controller.

    Policy action is selected from memory and current observation. Update occurs
    after the next observation. Nondeterministic transitions are adversarial.
    A reachable cycle of non-diagnosed beliefs disproves eventual diagnosis.
    """
    try:
        model = parse_model(packet)
        ctl = packet.get('controller')
        if not isinstance(ctl, dict):
            raise ContractError('controller missing')
        mem = _strings(ctl.get('memory'), 'controller.memory')
        m0 = ctl.get('initial_memory')
        if m0 not in mem:
            raise ContractError('invalid initial memory')
        policy, update = ctl.get('action'), ctl.get('update')
        if not isinstance(policy, dict) or set(policy) != set(mem):
            raise ContractError('action policy must cover memory')
        if not isinstance(update, dict) or set(update) != set(mem):
            raise ContractError('memory update must cover memory')
        for m in mem:
            if not isinstance(policy[m], dict) or set(policy[m]) != set(model.observations) or any(v not in model.actions for v in policy[m].values()):
                raise ContractError('invalid action policy row')
            if not isinstance(update[m], dict) or set(update[m]) != set(model.observations) or any(v not in mem for v in update[m].values()):
                raise ContractError('invalid memory update row')
        if not isinstance(max_beliefs, int) or max_beliefs < 1:
            raise ContractError('invalid resource bound')
    except (ContractError, TypeError, KeyError) as exc:
        return {'status': 'UNVERIFIED', 'reason': 'INVALID_CONTRACT', 'detail': str(exc)}

    # Initial observation is known before the first action, so partition I0.
    starts = [(frozenset(x for x in model.initial if model.obs[x] == ob), m0, ob)
              for ob in model.observations]
    starts = [x for x in starts if x[0]]
    graph: dict[tuple, list[tuple]] = {}
    parent: dict[tuple, tuple | None] = {x: None for x in starts}
    queue = deque(starts)
    while queue:
        node = queue.popleft()
        belief, memory, observation = node
        if belief & model.bad:
            return {'status': 'REJECTED', 'reason': 'REACHABLE_BAD_STATE',
                    'witness': _trace(parent, node), 'bad_states': sorted(belief & model.bad)}
        if len(parent) > max_beliefs:
            return {'status': 'UNVERIFIED', 'reason': 'RESOURCE_LIMIT', 'explored': len(parent)}
        act = policy[memory][observation]
        successors = set().union(*(model.transitions[x, act] for x in belief))
        graph[node] = []
        for next_obs in model.observations:
            next_belief = frozenset(x for x in successors if model.obs[x] == next_obs)
            if not next_belief:
                continue
            nxt = (next_belief, update[memory][next_obs], next_obs)
            graph[node].append(nxt)
            if nxt not in parent:
                parent[nxt] = node
                queue.append(nxt)

    # A node is diagnosed iff all its possible states have the same label.
    nondiagnosed = {n for n in graph if len({model.labels[x] for x in n[0]}) != 1}
    # Iterative DFS avoids recursion-depth failure on long finite paths.
    color: dict[tuple, int] = {}
    for root in nondiagnosed:
        if color.get(root, 0):
            continue
        color[root] = 1
        stack = [(root, iter(x for x in graph[root] if x in nondiagnosed))]
        positions = {root: 0}
        while stack:
            n, edges = stack[-1]
            nxt = next(edges, None)
            if nxt is None:
                color[n] = 2
                positions.pop(n)
                stack.pop()
                continue
            if nxt in positions:
                cyc = [frame[0] for frame in stack[positions[nxt]:]] + [nxt]
                return {'status': 'REJECTED', 'reason': 'NONDIAGNOSING_CYCLE',
                        'prefix': _trace(parent, cyc[0]), 'cycle': [_node(x) for x in cyc]}
            if not color.get(nxt, 0):
                color[nxt] = 1
                positions[nxt] = len(stack)
                stack.append((nxt, iter(x for x in graph[nxt] if x in nondiagnosed)))
    return {'status': 'VERIFIED', 'reason': 'FINITE_EXHAUSTIVE_FIXED_CONTROLLER',
            'explored_beliefs': len(graph), 'guarantee': 'safety_and_eventual_diagnosis',
            'scope': 'finite total model, fixed observation-memory controller'}


def _node(n):
    return {'belief': sorted(n[0]), 'memory': n[1], 'observation': n[2]}


def _trace(parent, n):
    result = []
    while n is not None:
        result.append(_node(n))
        n = parent[n]
    return list(reversed(result))

if __name__ == '__main__':
    import sys
    if len(sys.argv) != 2:
        raise SystemExit('usage: python adapter.py packet.json')
    with open(sys.argv[1], encoding='utf-8') as f:
        packet = json.load(f)
    result = verify(packet)
    print(json.dumps(result, ensure_ascii=False, indent=2))
    raise SystemExit(0 if result['status'] == 'VERIFIED' else 1)
