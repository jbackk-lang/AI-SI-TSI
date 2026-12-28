"""Role requirement matrices and exact linear dependencies; no phrase routing."""
from fractions import Fraction
from datetime import date, datetime
import json
import re

SCHEMA = 'tsi.task_matrix/1'
CONTRACTS = {
    'math.goal': ('operation', 'params'),
    'evidence.check': ('facts', 'query'),
    'math.linear': ('variables', 'relations'),
    'math.academic': ('task', 'params'),
    'muz.budget': ('context', 'today', 'profile', 'command'),
    'signal.analyze': ('values',),
}


def transport(value):
    if isinstance(value, (date, datetime)):
        return value.isoformat()
    if isinstance(value, Fraction):
        return str(value)
    if isinstance(value, dict):
        return {key: transport(item) for key, item in value.items()}
    if isinstance(value, (tuple, list)):
        return [transport(item) for item in value]
    return value


def exact(value):
    # JSON floats may already have lost information. Accept decimal strings instead.
    if isinstance(value, bool) or not isinstance(value, (str, int)):
        raise ValueError('Use integers or exact decimal/fraction strings, not JSON floats.')
    if isinstance(value, str) and (len(value) > 80 or not re.fullmatch(r'[+-]?\d+(?:\.\d+|/\d+)?', value)):
        raise ValueError('Invalid exact number.')
    return Fraction(value)


def linear_solve(slots):
    variables, relations = slots['variables'], slots['relations']
    if not isinstance(variables, list) or not 1 <= len(variables) <= 16:
        raise ValueError('Provide 1–16 variables.')
    if not isinstance(relations, list) or not 1 <= len(relations) <= 32:
        raise ValueError('Provide 1–32 relations.')
    names = [v['id'] for v in variables]
    if any(not isinstance(n, str) or not re.fullmatch(r'[A-Za-z][A-Za-z0-9_]{0,31}', n) for n in names) or len(set(names)) != len(names):
        raise ValueError('Variable identifiers must be unique.')
    units = {v['id']: v['unit'] for v in variables}
    if any(not isinstance(u, str) or not u.strip() for u in units.values()):
        raise ValueError('Every variable requires a unit; use 1 for dimensionless values.')
    rows = []
    for rel in relations:
        coeff = rel['coefficients']
        if not isinstance(coeff, dict) or not coeff or set(coeff) - set(names):
            raise ValueError('Unknown variable in relation.')
        if not isinstance(rel.get('source'), str) or not rel['source'].strip():
            raise ValueError('Every relation requires a source.')
        converted = {name: exact(value) for name, value in coeff.items()}
        if any(units[name] != rel['unit'] for name, val in converted.items() if val):
            raise ValueError('Units differ; convert explicitly before building a relation.')
        rows.append([converted.get(name, Fraction(0)) for name in names] + [exact(rel['rhs'])])
    original = [row[:] for row in rows]
    pivot = 0
    pivots = []
    for col in range(len(names)):
        found = next((r for r in range(pivot, len(rows)) if rows[r][col]), None)
        if found is None:
            continue
        rows[pivot], rows[found] = rows[found], rows[pivot]
        factor = rows[pivot][col]
        rows[pivot] = [v / factor for v in rows[pivot]]
        for r in range(len(rows)):
            if r != pivot:
                factor = rows[r][col]
                rows[r] = [a - factor*b for a, b in zip(rows[r], rows[pivot])]
        pivots.append(col)
        pivot += 1
    matrix = {'columns': names, 'A': [[str(v) for v in row[:-1]] for row in original],
              'b': [str(row[-1]) for row in original], 'rank': len(pivots),
              'sources': [rel['source'] for rel in relations]}
    if any(not any(row[:-1]) and row[-1] for row in rows):
        return {'status': 'contradiction', 'state': 'F', 'matrix': matrix}
    if len(pivots) < len(names):
        return {'status': 'needs_data', 'state': 'U', 'matrix': matrix,
                'free_variables': [n for i, n in enumerate(names) if i not in pivots]}
    solution = [Fraction(0)] * len(names)
    for i, col in enumerate(pivots):
        solution[col] = rows[i][-1]
    residuals = [sum(a*b for a, b in zip(row[:-1], solution)) - row[-1] for row in original]
    assert all(v == 0 for v in residuals)
    return {'status': 'solved', 'state': 'T', 'matrix': matrix,
            'values': {name: {'exact': str(value), 'unit': units[name]} for name, value in zip(names, solution)},
            'residuals': [str(v) for v in residuals], 'verification': 'exact_substitution'}


class MatrixCore:
    """Same protocol for learned or symbolic specialists; no arbitrary execution."""
    def __init__(self, handlers=None):
        self.handlers = {'math.linear': linear_solve}
        from .local_tools import local_handlers
        self.handlers.update(local_handlers())
        from pathlib import Path
        folder = Path(__file__).parent/'artifacts/shared_evidence'
        if (folder/'active.json').is_file():
            from .evidence import EvidenceService
            self.handlers['evidence.check'] = EvidenceService(folder)
        for name, handler in (handlers or {}).items():
            if name not in CONTRACTS or not callable(handler):
                raise ValueError('Unknown capability or invalid handler.')
            self.handlers[name] = handler

    def capabilities(self):
        columns = sorted({slot for slots in CONTRACTS.values() for slot in slots})
        return {'schema': SCHEMA, 'tasks': list(CONTRACTS), 'columns': columns,
                'required_role_matrix': [[int(col in slots) for col in columns] for slots in CONTRACTS.values()],
                'available': sorted(self.handlers), 'version': '0.6.0'}

    def runtime_revision(self):
        from pathlib import Path
        import hashlib
        folder = Path(__file__).parent
        parts = [path.read_bytes() for path in sorted(folder.glob('*.py'))]
        parts.extend(path.read_bytes() for path in sorted(folder.glob('*.json')))
        config = folder.parent/'tsi_modules.json'
        if config.is_file():
            parts.append(config.read_bytes())
            paths = json.loads(config.read_text(encoding='utf-8'))
            if paths.get('math_manager'):
                manager=(folder.parent/paths['math_manager']).resolve()
                parts.extend(p.read_bytes() for p in sorted(manager.glob('*.py')))
            for key,relative in (('signal_root','artifacts/signal_analysis/active.json'),('muz_root','prereg/FROZEN.json')):
                if key in paths:
                    version_file=(folder.parent/paths[key]/relative).resolve()
                    if version_file.is_file():parts.append(version_file.read_bytes())
            if paths.get('signal_root'):
                source=(folder.parent/paths['signal_root']/'signal_analysis.py').resolve()
                if source.is_file():parts.append(source.read_bytes())
            if paths.get('muz_root'):
                muz=(folder.parent/paths['muz_root']).resolve()
                for relative in ('bridge.py','muz/decisions.py','muz/pipeline.py'):
                    source=muz/relative
                    if source.is_file():parts.append(source.read_bytes())
        meta = folder/'artifacts/shared_evidence/active.json'
        if meta.is_file():
            parts.append(meta.read_bytes())
        parts.append(json.dumps(sorted(self.handlers)).encode())
        return hashlib.sha256(b'\0'.join(parts)).hexdigest()

    def workflow_runner(self, state_directory, *, engine_revision=None, verifiers=None):
        from .workflow import WorkflowRunner
        from .workflow_checks import DEFAULT_CHECKS
        checks = dict(DEFAULT_CHECKS)
        checks.update(verifiers or {})
        if verifiers and not engine_revision:
            raise ValueError('Custom verifiers require a host-supplied engine revision.')
        return WorkflowRunner(self, state_directory, checks, engine_revision=engine_revision or self.runtime_revision())

    def plan(self, text, context=None):
        from .planner import GoalPlanner
        result = GoalPlanner(self).plan(text, context)
        if result.get('status') == 'planned':
            missing = sorted({s['request']['goal'] for s in result['plan']['steps']} - set(self.handlers))
            if missing:
                return {'status':'adapter_unavailable', 'missing_tools':missing, 'reading':result['reading']}
        return result

    def run(self, packet):
        # Require a transportable JSON object, never executable expressions/callbacks.
        json.dumps(packet, allow_nan=False)
        if not isinstance(packet, dict) or packet.get('schema') != SCHEMA:
            raise ValueError('Unsupported task matrix schema.')
        goal = packet.get('goal')
        if goal not in CONTRACTS:
            return {'status': 'unsupported', 'state': 'U', 'goal': goal}
        slots = packet.get('slots')
        if not isinstance(slots, dict):
            raise ValueError('Slots must be an object.')
        sources = packet.get('sources')
        if not isinstance(sources, list) or not sources or any(not isinstance(s, str) or not s.strip() for s in sources):
            raise ValueError('Provide source identifiers for the input.')
        interpretation = packet.get('interpretation')
        if interpretation not in ('explicit', 'confirmed'):
            return {'status': 'needs_confirmation', 'state': 'U', 'goal': goal,
                    'reason': 'The proposed language interpretation requires confirmation.'}
        missing = [name for name in CONTRACTS[goal] if name not in slots or slots[name] is None]
        if missing:
            return {'status': 'needs_data', 'state': 'U', 'goal': goal, 'missing_roles': missing}
        if goal not in self.handlers:
            return {'status': 'adapter_unavailable', 'state': 'U', 'goal': goal}
        result = self.handlers[goal](slots)
        if not isinstance(result, dict):
            raise TypeError('Specialist result must be an object.')
        result = transport(result)
        json.dumps(result, allow_nan=False)
        # T/F/U describes only the submitted constraints, never universal truth.
        return {'schema': SCHEMA, 'goal': goal, 'sources': sources,
                'interpretation': interpretation, 'result': result,
                'status': result.get('status', 'completed'),
                'state': result.get('state') if result.get('state') in ('T', 'F', 'U') else 'U'}
