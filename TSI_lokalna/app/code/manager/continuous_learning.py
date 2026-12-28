"""Persistent, local training cycles for the additional correction reader.

The dashboard owns a daemon supervisor. A bounded subprocess trains candidates.
SQLite transactions coordinate parallel dashboards, pause, promotion and rollback.
"""
import argparse
import hashlib
import json
import os
import sqlite3
import subprocess
import sys
import threading
import time
import uuid
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
DEFAULT = Path(os.environ.get('TSI_LEARNING_DIRECTORY', str(ROOT/'runtime/continuous_learning')))
BOOK = Path(os.environ.get('TSI_LESSON_BOOK', str(ROOT/'runtime/matrix_lessons.sqlite')))
MIN_TRAIN = 12
MIN_HOLDOUT = 6
INTERVAL = 1800
TIMEOUT = 120


def digest(value):
    return hashlib.sha256(value).hexdigest()


def atomic(path, value):
    temporary = path.with_suffix('.'+uuid.uuid4().hex+'.tmp')
    temporary.write_text(json.dumps(value, ensure_ascii=False), encoding='utf-8')
    os.replace(temporary, path)


class Engine:
    def __init__(self, directory=DEFAULT, book=BOOK):
        self.directory = Path(directory).resolve()
        self.book = Path(book).resolve()
        self.directory.mkdir(parents=True, exist_ok=True)
        self.versions = self.directory/'versions'
        self.versions.mkdir(exist_ok=True)
        self.db = sqlite3.connect(self.directory/'state.sqlite', timeout=10)
        self.db.row_factory = sqlite3.Row
        self.db.execute('CREATE TABLE IF NOT EXISTS state (id INTEGER PRIMARY KEY CHECK(id=1), body TEXT NOT NULL)')
        self.db.execute('INSERT OR IGNORE INTO state VALUES(1,?)', (json.dumps({'enabled': True, 'active': None, 'previous': None, 'job': None, 'last': None}),))
        self.db.commit()

    def close(self):
        self.db.close()

    def state(self):
        return json.loads(self.db.execute('SELECT body FROM state WHERE id=1').fetchone()[0])

    def save(self, state):
        self.db.execute('UPDATE state SET body=? WHERE id=1', (json.dumps(state),))

    def snapshot(self):
        from continuous_reader import example
        rows = []
        if self.book.exists():
            # Read only; do not create or modify the user's lesson book here.
            with sqlite3.connect(self.book.as_uri()+'?mode=ro', uri=True, timeout=5) as db:
                db.row_factory = sqlite3.Row
                rows = [dict(r) for r in db.execute("SELECT id,text,expected,split FROM cases WHERE status='confirmed' AND split IN ('training','holdout') ORDER BY id LIMIT 2001")]
        if len(rows) > 2000:
            return {'training': [], 'holdout': [], 'excluded': [{'reason': 'Limit 2000 przydzielonych lekcji; potrzebny przegląd zbioru.'}], 'fingerprint': '', 'ready': False, 'reason': 'Przekroczono limit zbioru.'}
        fingerprint = digest(json.dumps(rows, ensure_ascii=False, sort_keys=True).encode())
        compiled, excluded = [], []
        for row in rows:
            try:
                compiled.append(example(row))
            except ValueError as error:
                excluded.append({'id': row['id'], 'reason': str(error)})
        # Different numbers do not turn an identical wording into an independent exam.
        held = {r['masked'] for r in compiled if r['split'] == 'holdout'}
        training = [r for r in compiled if r['split'] == 'training' and r['masked'] not in held]
        for row in compiled:
            if row['split'] == 'training' and row['masked'] in held:
                excluded.append({'id': row['id'], 'reason': 'Ten sam opis ze zmienionymi liczbami znajduje się w sprawdzianie; wyłączono z treningu.'})
        holdout = [r for r in compiled if r['split'] == 'holdout']
        labels = Counter(r['label'] for r in training)
        reason = ''
        if len(training) < MIN_TRAIN or len(holdout) < MIN_HOLDOUT:
            reason = f'Potrzeba co najmniej {MIN_TRAIN} lekcji i {MIN_HOLDOUT} osobnych przykładów sprawdzianu w obsługiwanym zakresie.'
        elif len(labels) < 2 or min(labels.values()) < 4:
            reason = 'Potrzeba co najmniej dwóch różnych struktur wzoru i czterech lekcji dla każdej.'
        elif len(labels) > 16:
            reason = 'Pierwszy etap obsługuje najwyżej 16 różnych struktur wzoru w jednym modelu.'
        elif any(sum(r['label'] == label for r in holdout) < 2 for label in labels) or any(r['label'] not in labels for r in holdout):
            reason = 'Każda uczona struktura wymaga co najmniej dwóch osobnych przykładów sprawdzianu; sprawdzian musi dotyczyć uczonych struktur.'
        return {'training': training, 'holdout': holdout, 'excluded': excluded, 'fingerprint': fingerprint,
                'ready': not reason, 'reason': reason}

    def load(self, version):
        if not version:
            return None
        try:
            name = version['id']
            if not isinstance(name, str) or len(name) != 32 or any(c not in '0123456789abcdef' for c in name):
                return None
            path = self.versions/(name+'.json')
            raw = path.read_bytes()
            if len(raw) > 32*1024*1024 or digest(raw) != version['sha256']:
                return None
            model = json.loads(raw)
            if model.get('schema') != 'tsi.correction_reader/1':
                return None
            return model
        except (OSError, ValueError, KeyError, TypeError):
            return None

    def status(self):
        from geometry_relation_reader import status as geometry_status
        state = self.state()
        data = self.snapshot()
        job = state.get('job')
        if job and time.time()-job['started'] > TIMEOUT+60:
            self.finish(job['id'], {'status': 'failed', 'reason': 'Cykl nie zakończył się w limicie czasu.'})
            state = self.state()
        active = state.get('active')
        return {'geometry_reader':geometry_status(),'enabled': state['enabled'], 'active': active, 'active_valid': bool(self.load(active)),
                'can_rollback': bool(active), 'busy': bool(state.get('job')), 'last': state.get('last'),
                'training': len(data['training']), 'holdout': len(data['holdout']), 'excluded': data['excluded'],
                'ready': data['ready'], 'reason': data['reason'], 'minimum_training': MIN_TRAIN,
                'minimum_holdout': MIN_HOLDOUT, 'interval_seconds': INTERVAL,
                'scope': 'Dodatkowy uczony czytnik opisów działań z 2–4 różnymi liczbami. Chronione modele i istniejące rozwiązania pozostają nadrzędne.',
                'schedule': 'Sprawdzenie nowych danych co minutę przy uruchomionym dashboardzie; trening najwyżej co 30 minut i tylko po zmianie zbioru.'}

    def toggle(self, enabled):
        if type(enabled) is not bool:
            raise ValueError('Podaj włączenie albo wstrzymanie nauki.')
        with self.db:
            self.db.execute('BEGIN IMMEDIATE')
            state = self.state()
            state['enabled'] = enabled
            self.save(state)
        return self.status()

    def rollback(self):
        with self.db:
            self.db.execute('BEGIN IMMEDIATE')
            state = self.state()
            if not state['active']:
                raise ValueError('Nie ma wdrożonej dodatkowej wersji do cofnięcia.')
            previous = state.get('previous')
            if previous and not self.load(previous):
                raise ValueError('Poprzednia wersja nie przeszła kontroli integralności.')
            state.update(active=previous, previous=None, enabled=False)
            state['last'] = {'status': 'rolled_back', 'finished': time.time(), 'fingerprint': (state.get('last') or {}).get('fingerprint'), 'reason': 'Cofnięto dodatkowy czytnik i wstrzymano dalszy trening.'}
            self.save(state)
        return self.status()

    def monitor(self):
        state = self.state()
        version = state['active']
        if not version:
            return False
        model = self.load(version)
        data = self.snapshot()
        from continuous_reader import predict
        def mistakes(candidate):
            errors = []
            for row in data['training'] + data['holdout']:
                result = predict(candidate, row['text'])
                if result and result['learned_template'] != row['label']:
                    errors.append(row['id'])
            return errors
        errors = mistakes(model) if model else ['integrity']
        if not errors:
            return False
        with self.db:
            self.db.execute('BEGIN IMMEDIATE')
            current = self.state()
            if current['active'] != version:
                return False
            previous = self.load(current['previous'])
            restore = current['previous'] if previous and not mistakes(previous) else None
            current.update(active=restore, previous=None, enabled=False)
            current['last'] = {'status': 'regression_stopped', 'finished': time.time(),
                               'fingerprint': data['fingerprint'],
                               'reason': 'Potwierdzona poprawka ujawniła błędny odczyt albo uszkodzony plik. Cofnięto dodatkową wersję i wstrzymano trening.',
                               'case_ids': errors}
            self.save(current)
        return True

    def claim(self, manual=False):
        data = self.snapshot()
        with self.db:
            self.db.execute('BEGIN IMMEDIATE')
            state = self.state()
            if state['job'] or not state['enabled'] or not data['ready']:
                return None
            last = state.get('last') or {}
            if not manual and (last.get('fingerprint') == data['fingerprint'] or time.time()-last.get('finished', 0) < INTERVAL):
                return None
            job = {'id': uuid.uuid4().hex, 'started': time.time(), 'fingerprint': data['fingerprint'], 'baseline': state['active']}
            state['job'] = job
            self.save(state)
        return job

    def finish(self, token, report, candidate=None):
        with self.db:
            self.db.execute('BEGIN IMMEDIATE')
            state = self.state()
            job = state.get('job')
            if not job or job['id'] != token:
                return False
            # Pausing/rollback or a changed lesson bank prevents stale deployment.
            current_data = self.snapshot()
            if candidate and (not state['enabled'] or state['active'] != job['baseline'] or current_data['fingerprint'] != job['fingerprint']):
                report = dict(report, status='rejected', reason='Zmieniły się dane, stan nauki lub wersja bazowa podczas treningu.')
                candidate = None
            if candidate and report.get('status') == 'promoted' and self.load(candidate):
                state['previous'] = state['active']
                state['active'] = candidate
            elif report.get('status') == 'promoted':
                report = dict(report, status='failed', reason='Nie udało się potwierdzić pliku kandydata.')
            state['job'] = None
            state['last'] = dict(report, finished=time.time(), fingerprint=job['fingerprint'])
            self.save(state)
            atomic(self.directory/('report-'+token+'.json'), state['last'])
        return True

    def train(self, token):
        state = self.state()
        job = state.get('job')
        if not job or job['id'] != token:
            return
        try:
            data = self.snapshot()
            if not data['ready'] or data['fingerprint'] != job['fingerprint']:
                self.finish(token, {'status': 'rejected', 'reason': 'Zmieniony albo niewystarczający zbiór.'})
                return
            from continuous_reader import fit, assess, predict
            previous = self.load(job['baseline'])
            if job['baseline'] and previous is None:
                self.finish(token, {'status': 'rejected', 'reason': 'Nie można sprawdzić dotychczasowej wersji. Użyj cofnięcia wdrożenia.'})
                return
            model = fit(data['training'])
            report = assess(model, data['holdout'], previous)
            training_errors = [row['id'] for row in data['training']
                               if not predict(model, row['text']) or predict(model, row['text'])['learned_template'] != row['label']]
            report['training_errors'] = training_errors
            report['passed'] = report['passed'] and not training_errors
            model['probes'] += [{k: row[k] for k in ('id', 'text', 'expected')} for row in data['holdout']]
            version = None
            if report['passed']:
                name = uuid.uuid4().hex
                path = self.versions/(name+'.json')
                atomic(path, model)
                version = {'id': name, 'sha256': digest(path.read_bytes()), 'created': time.time()}
            self.finish(token, {'status': 'promoted' if version else 'rejected', 'evaluation': report,
                                'training': len(data['training']), 'holdout': len(data['holdout'])}, version)
        except Exception as error:
            self.finish(token, {'status': 'failed', 'reason': str(error)[:500]})

    def cycle(self, manual=False):
        if self.monitor():
            return False
        self.status()  # Retire a crashed, expired job before claiming a new one.
        job = self.claim(manual)
        if not job:
            return False
        command = [sys.executable, '-I', '-B', str(Path(__file__).resolve()), '--directory', str(self.directory),
                   '--book', str(self.book), '--job', job['id']]
        options = {'creationflags': subprocess.CREATE_NO_WINDOW} if os.name == 'nt' else {}
        try:
            result = subprocess.run(command, stdin=subprocess.DEVNULL, stdout=subprocess.PIPE, stderr=subprocess.PIPE,
                                    timeout=TIMEOUT, **options)
            if result.returncode:
                self.finish(job['id'], {'status': 'failed', 'reason': 'Proces treningu zakończył się niepowodzeniem.'})
        except subprocess.TimeoutExpired:
            self.finish(job['id'], {'status': 'failed', 'reason': f'Przerwano trening po {TIMEOUT} sekundach.'})
        except OSError as error:
            self.finish(job['id'], {'status': 'failed', 'reason': str(error)[:300]})
        return True


def infer(text, directory=DEFAULT, book=BOOK):
    # Never create training storage merely because someone submitted an equation.
    if not (Path(directory)/'state.sqlite').exists():
        return None
    engine = None
    try:
        engine = Engine(directory, book)
        state = engine.state()
        model = engine.load(state['active'])
        if not model:
            return None
        from continuous_reader import predict
        result = predict(model, text)
        if result:
            result['learning_version'] = state['active']['id']
        return result
    except (sqlite3.Error, OSError, ValueError):
        return None
    finally:
        if engine:
            engine.close()


_wake = threading.Event()
_manual = threading.Event()


def action(request, directory=DEFAULT, book=BOOK):
    engine = Engine(directory, book)
    try:
        name = request.get('action')
        if name == 'learning_geometry_toggle':
            from geometry_relation_reader import toggle
            toggle(request.get('enabled'))
            return engine.status()
        if name == 'learning_toggle':
            result = engine.toggle(request.get('enabled'))
            _wake.set()
            return result
        if name == 'learning_rollback':
            return engine.rollback()
        if name == 'learning_check':
            _manual.set()
            _wake.set()
        return engine.status()
    finally:
        engine.close()


def supervise(stop):
    while not stop.is_set():
        engine = None
        try:
            engine = Engine()
            manual = _manual.is_set()
            _manual.clear()
            engine.cycle(manual)
        except (sqlite3.Error, OSError, ValueError):
            pass  # A training issue must not interrupt the mathematical dashboard.
        finally:
            if engine:
                engine.close()
        _wake.wait(60)
        _wake.clear()


def start():
    stop = threading.Event()
    thread = threading.Thread(target=supervise, args=(stop,), name='tsi-learning-supervisor', daemon=True)
    thread.start()
    return stop


def automatic_split(text):
    """A fixed wording group always gets the same split, even with new numbers."""
    from continuous_reader import reading
    masked = reading(text)[0]
    return 'holdout' if int(digest(masked.encode())[:8], 16) % 5 == 0 else 'training'


if __name__ == '__main__':
    # -I intentionally omits the module directory, including in the portable runtime.
    sys.path.insert(0, str(Path(__file__).resolve().parent))
    parser = argparse.ArgumentParser()
    parser.add_argument('--directory', required=True)
    parser.add_argument('--book', required=True)
    parser.add_argument('--job', required=True)
    args = parser.parse_args()
    engine = Engine(args.directory, args.book)
    try:
        engine.train(args.job)
    finally:
        engine.close()
