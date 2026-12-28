"""Durable execution of an explicit plan using registered TSI capabilities."""
from pathlib import Path
import copy
import hashlib
import json
import os
import re
import uuid
from contextlib import contextmanager


class WorkflowBusy(OSError):
    pass


def digest(value):
    return hashlib.sha256(json.dumps(value, sort_keys=True, ensure_ascii=False,
                                    allow_nan=False, separators=(',', ':')).encode()).hexdigest()


@contextmanager
def checkpoint_lock(path):
    # OS locks are released after a process crash; an abandoned lock file does
    # not prevent recovery. Keep the file to avoid a delete/recreate lock race.
    with path.with_suffix('.lock').open('a+b') as stream:
        stream.seek(0, 2)
        if stream.tell() == 0:
            stream.write(b'0')
            stream.flush()
        stream.seek(0)
        if os.name == 'nt':
            import msvcrt
            try:
                msvcrt.locking(stream.fileno(), msvcrt.LK_NBLCK, 1)
            except OSError as error:
                raise WorkflowBusy('The task is already running.') from error
            try:
                yield
            finally:
                stream.seek(0)
                msvcrt.locking(stream.fileno(), msvcrt.LK_UNLCK, 1)
        else:
            import fcntl
            try:
                fcntl.flock(stream, fcntl.LOCK_EX | fcntl.LOCK_NB)
            except OSError as error:
                raise WorkflowBusy('The task is already running.') from error
            try:
                yield
            finally:
                fcntl.flock(stream, fcntl.LOCK_UN)


class WorkflowRunner:
    """Plan execution, not a raw-language planner or an external AI connection.

    The host supplies independent result verifiers. Existing completed read-only
    steps are reused only when their resolved input and saved result are intact.
    """
    def __init__(self, core, state_directory, verifiers, *, engine_revision):
        self.core = core
        self.directory = Path(state_directory)
        self.directory.mkdir(parents=True, exist_ok=True)
        self.verifiers = dict(verifiers)
        if not isinstance(engine_revision, str) or not engine_revision:
            raise ValueError('A model/tool/verifier revision is required for safe resume.')
        self.engine_revision = engine_revision

    def _path(self, task_id):
        if not isinstance(task_id, str) or not re.fullmatch(r'[A-Za-z0-9][A-Za-z0-9_-]{0,63}', task_id):
            raise ValueError('Invalid task identifier.')
        return self.directory/(task_id+'.json')

    def _save(self, path, state):
        data = copy.deepcopy(state)
        data['integrity'] = digest(data)
        temporary = path.with_name(path.name+'.'+uuid.uuid4().hex+'.tmp')
        try:
            with temporary.open('w', encoding='utf-8') as stream:
                json.dump(data, stream, ensure_ascii=False, allow_nan=False, indent=2)
                stream.flush()
                os.fsync(stream.fileno())
            os.replace(temporary, path)
        finally:
            if temporary.exists():
                temporary.unlink()

    def _load(self, path):
        data = json.loads(path.read_text(encoding='utf-8'))
        expected = data.pop('integrity', None)
        if expected != digest(data):
            raise ValueError('Workflow checkpoint integrity mismatch.')
        return data

    def _validate(self, plan):
        if not isinstance(plan, dict) or plan.get('schema') != 'tsi.workflow/1':
            raise ValueError('Invalid workflow schema.')
        if not isinstance(plan.get('goal'), str) or not plan['goal'].strip():
            raise ValueError('An explicit goal is required.')
        steps = plan.get('steps')
        if not isinstance(steps, list) or not 1 <= len(steps) <= 32:
            raise ValueError('Provide 1–32 steps.')
        identifiers = []
        for step in steps:
            name = step.get('id')
            if not isinstance(name, str) or not re.fullmatch(r'[A-Za-z][A-Za-z0-9_]{0,31}', name) or name in identifiers:
                raise ValueError('Step identifiers must be unique.')
            if step.get('verify') not in self.verifiers:
                raise ValueError('Every step requires a registered independent verifier.')
            if step.get('effect') != 'read_only':
                raise ValueError('This runner supports read-only analysis and drafts only.')
            if not isinstance(step.get('request'), dict):
                raise ValueError('A task matrix request is required.')
            identifiers.append(name)
        digest(plan)

    def _resolve(self, value, inputs, records):
        if isinstance(value, dict):
            if set(value) == {'$input'}:
                return self._lookup(inputs, value['$input'])
            if set(value) == {'$step'}:
                tokens = value['$step'].split('.')
                name = tokens.pop(0)
                record = records.get(name)
                if not record or record['status'] != 'completed':
                    raise KeyError('Dependency is not completed: '+name)
                return self._lookup(record['response'], '.'.join(tokens))
            return {k:self._resolve(v, inputs, records) for k,v in value.items()}
        if isinstance(value, list):
            return [self._resolve(v, inputs, records) for v in value]
        return value

    @staticmethod
    def _lookup(data, path):
        if not isinstance(path, str):
            raise ValueError('Reference path must be text.')
        for key in path.split('.') if path else []:
            data = data[int(key)] if isinstance(data, list) else data[key]
        return copy.deepcopy(data)

    def run(self, task_id, plan, inputs=None, max_steps=None):
        with checkpoint_lock(self._path(task_id)):
            return self._run(task_id, plan, inputs, max_steps)

    def _run(self, task_id, plan, inputs=None, max_steps=None):
        self._validate(plan)
        if max_steps is not None and (type(max_steps) is not int or max_steps < 1):
            raise ValueError('max_steps must be a positive integer.')
        path = self._path(task_id)
        state = self._load(path) if path.exists() else {
            'schema':'tsi.workflow_state/1', 'task_id':task_id, 'plan_sha256':digest(plan),
            'goal':plan['goal'], 'records':{}, 'runs':0, 'executions':0, 'history':[]}
        if state['plan_sha256'] != digest(plan):
            raise ValueError('A saved task cannot silently change its plan; use a new task identifier.')
        state['runs'] += 1
        state['status'] = 'running'
        state.pop('consultation', None)
        # Inputs must be supplied again to resume; no stale private source is assumed.
        inputs = inputs or {}
        digest(inputs)
        executed = 0
        for step in plan['steps']:
            name = step['id']
            try:
                request = self._resolve(step['request'], inputs, state['records'])
            except (KeyError, IndexError) as error:
                state['status'] = 'needs_data'
                state['consultation'] = self._question(plan, state, name, 'missing_input', str(error))
                self._save(path, state)
                return state
            old = state['records'].get(name)
            input_hash = digest({'request':request, 'inputs':inputs, 'engine_revision':self.engine_revision})
            if old and old['status'] == 'completed' and old['input_sha256'] == input_hash:
                if old['response_sha256'] != digest(old['response']):
                    raise ValueError('Saved response integrity mismatch.')
                continue
            if max_steps is not None and executed >= max_steps:
                state['status'] = 'paused'
                self._save(path, state)
                return state
            # Invalidate this step and descendants before execution, including a
            # crash between the tool invocation and checkpoint commit.
            position = plan['steps'].index(step)
            for later in plan['steps'][position:]:
                state['records'].pop(later['id'], None)
            state['records'][name] = {'status':'running', 'input_sha256':input_hash}
            self._save(path, state)
            try:
                response = self.core.run(request)
                verification = self.verifiers[step['verify']](request, response)
                if not isinstance(verification, dict) or type(verification.get('passed')) is not bool:
                    raise ValueError('Verifier must return an explicit passed boolean.')
                digest(verification)
            except Exception as error:
                response = {'status':'execution_error', 'message':str(error)}
                verification = {'passed':False, 'reason':'tool_or_verifier_error'}
            executed += 1
            state['executions'] += 1
            passed = verification['passed']
            state['records'][name] = {'status':'completed' if passed else 'needs_consultation',
                'input_sha256':input_hash, 'response':response,
                'response_sha256':digest(response), 'verification':verification}
            state['history'].append({'step':name,'run':state['runs'],'passed':passed})
            if not passed:
                state['status'] = 'needs_consultation'
                state['consultation'] = self._question(plan, state, name,
                    verification.get('reason', 'unverified_result'), response, request)
                self._save(path, state)
                return state
            self._save(path, state)
        state['status'] = 'completed'
        state['completion_scope'] = 'explicit_plan_and_registered_verifiers'
        self._save(path, state)
        return state

    @staticmethod
    def _question(plan, state, name, reason, problem, request=None):
        return {'goal':plan['goal'], 'step':name, 'reason':reason, 'problem':problem,
                'completed_steps':[key for key,value in state['records'].items() if value['status']=='completed'],
                'source_evidence':{'request':request, 'sources':request.get('sources', []) if request else []},
                'question':'Jakie dane lub uzasadniona korekta pozwolą potwierdzić ten krok?',
                'external_provider_connected':False}
