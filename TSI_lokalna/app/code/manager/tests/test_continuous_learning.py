import json
import time
from pathlib import Path
import pytest
from learning_cases import LessonBook
from continuous_reader import example, reading, template, fit, predict, assess
from continuous_learning import Engine, infer, atomic, digest, INTERVAL


def rows():
    train = ['wylicz {op} liczb 2 oraz 3', 'policz {op} wartości 4 i 7',
             'wylicz teraz {op} wartości 5 oraz 9', 'policz teraz {op} liczb 6 i 11',
             '{op} liczb 8 oraz 13 policz', '{op} wartości 10 i 17 wylicz']
    held = ['teraz policz {op} wartości 19 oraz 23', 'wylicz {op} liczb 29 i 31',
            '{op} liczb 37 i 41 wylicz teraz']
    from continuous_reader import NUMBER
    result = []
    for op, sign in [('dodanie', '+'), ('odjęcie', '-')]:
        for split, phrases in [('training', train), ('holdout', held)]:
            for phrase in phrases:
                text = phrase.format(op=op)
                values = [m.group() for m in NUMBER.finditer(text)]
                result.append({'id': str(len(result)), 'text': text, 'expected': sign.join(values), 'split': split})
    return result


@pytest.fixture
def samples():
    return [example(row) for row in rows()]


@pytest.fixture(scope='module')
def model():
    return fit([example(row) for row in rows() if row['split'] == 'training'])


@pytest.fixture
def engine(tmp_path):
    book = LessonBook(tmp_path/'book.sqlite')
    for row in rows():
        saved = book.add(row['text'], row['expected'], 'Jawne działanie i kolejność argumentów', True)
        book.assign(saved['id'], row['split'])
    book.close()
    engine = Engine(tmp_path/'learning', tmp_path/'book.sqlite')
    yield engine
    engine.close()


def test_learns_unseen_wording_and_new_numbers(model, samples):
    report = assess(model, [r for r in samples if r['split'] == 'holdout'])
    assert report['passed'], report
    result = predict(model, 'wylicz dodanie liczb 101 oraz 203')
    assert result and result['result'] == '304'
    result = predict(model, 'wylicz odjęcie liczb 203 oraz 101')
    assert result and result['result'] == '102'


@pytest.mark.parametrize('text', ['nie wylicz dodanie liczb 3 oraz 5',
    'wylicz dodanie liczb 3 oraz 5 jeśli x=2', 'wylicz dodanie liczb 3 oraz 5 i pole koła',
    'wylicz dodanie liczb 3 oraz 3', 'wylicz nieznane działanie liczb 3 oraz 5',
    'wylicz dodanie liczb 3 oraz 5 zamiast odjęcia', 'wylicz dodanie liczb 3 oraz 5 oraz 7'])
def test_abstains_on_unsupported_and_extended_tasks(model, text):
    assert predict(model, text) is None


def test_numeric_alignment_preserves_reverse_order_and_nesting():
    values = reading('odejmij od 3 wartość 8 oraz pomnóż przez 2.')[1]
    assert template('(3-8)*2', values) == '((slot0-slot1)*slot2)'
    assert template('8-3', values[:2]) == '(slot1-slot0)'
    with pytest.raises(ValueError): template('3*2', [3, 8])
    with pytest.raises(ValueError): template('3+x', [3, 8])


def test_pending_and_unassigned_do_not_train(tmp_path):
    book = LessonBook(tmp_path/'book.sqlite')
    book.add('wylicz dodanie liczb 3 oraz 5')
    book.add('wylicz dodanie liczb 4 oraz 6', '4+6', 'Poprawne dodawanie', True)
    book.close()
    engine = Engine(tmp_path/'learn', tmp_path/'book.sqlite')
    try:
        assert engine.status()['training'] == engine.status()['holdout'] == 0
        assert not engine.claim()
        assert engine.state()['active'] is None
    finally: engine.close()


def test_minimums_and_duplicate_wordings_do_not_leak(engine):
    assert engine.snapshot()['ready']
    book = LessonBook(engine.book)
    row = book.add('wylicz dodanie liczb 29 i 31', '29+31', 'Właściwe działanie', True)
    assert row['split'] == 'holdout'
    row = book.add('wylicz dodanie liczb 43 i 47', '43+47', 'Właściwe działanie', True)
    book.assign(row['id'], 'training')
    book.close()
    data = engine.snapshot()
    assert any('sprawdzianie' in row['reason'] for row in data['excluded'])
    assert not {r['masked'] for r in data['training']} & {r['masked'] for r in data['holdout']}


def test_job_exclusion_changed_data_pause_and_rollback(engine, model):
    job = engine.claim()
    assert job and not engine.claim(manual=True)
    version = {'id': 'a'*32}
    path = engine.versions/(version['id']+'.json')
    atomic(path, model)
    version['sha256'] = digest(path.read_bytes())
    engine.toggle(False)
    assert engine.finish(job['id'], {'status': 'promoted'}, version)
    assert engine.state()['active'] is None
    engine.toggle(True)
    job = engine.claim(manual=True)
    assert job
    assert engine.finish(job['id'], {'status': 'promoted'}, version)
    assert infer('wylicz dodanie liczb 101 oraz 203', engine.directory, engine.book)['result'] == '304'
    engine.rollback()
    assert not engine.status()['enabled'] and engine.state()['active'] is None
    assert infer('wylicz dodanie liczb 101 oraz 203', engine.directory, engine.book) is None


def test_stale_dataset_cannot_be_promoted(engine, model):
    job = engine.claim()
    path = engine.versions/('b'*32+'.json'); atomic(path, model)
    version = {'id': 'b'*32, 'sha256': digest(path.read_bytes())}
    book = LessonBook(engine.book)
    row = book.add('nowa lekcja liczb 2 i 7', '2+7', 'Zmiana zbioru podczas treningu', True)
    book.assign(row['id'], 'training'); book.close()
    engine.finish(job['id'], {'status': 'promoted'}, version)
    assert engine.state()['active'] is None
    assert engine.state()['last']['status'] == 'rejected'


def test_corrupt_model_falls_back(engine, model):
    path = engine.versions/('c'*32+'.json');atomic(path, model)
    version = {'id':'c'*32, 'sha256':digest(path.read_bytes())}
    job = engine.claim();engine.finish(job['id'], {'status':'promoted'}, version)
    path.write_text('{}')
    assert not engine.status()['active_valid']
    assert infer('wylicz dodanie liczb 3 oraz 8', engine.directory, engine.book) is None


def test_repeat_failed_dataset_waits_for_new_data(engine):
    job = engine.claim();engine.finish(job['id'], {'status':'rejected'})
    assert not engine.claim()
    assert engine.claim(manual=True)


def test_bad_holdout_cannot_pass(model, samples):
    held = [r.copy() for r in samples if r['split']=='holdout']
    for row in held:
        row['label'] = '(slot0*slot1)'
    assert not assess(model, held)['passed']


def test_subprocess_cycle_and_persistence(engine):
    assert engine.cycle(manual=True)
    state = engine.state()
    assert state['last']['status']=='promoted', state
    again = Engine(engine.directory, engine.book)
    try:
        assert again.state()['active']==state['active']
        assert not again.cycle()
    finally: again.close()


def test_confirmed_mistake_stops_and_removes_active_model(engine, model):
    wrong = json.loads(json.dumps(model));wrong['labels'] = list(reversed(wrong['labels']))
    path=engine.versions/('d'*32+'.json');atomic(path,wrong)
    version={'id':'d'*32,'sha256':digest(path.read_bytes())}
    job=engine.claim();engine.finish(job['id'],{'status':'promoted'},version)
    assert engine.monitor()
    assert engine.state()['active'] is None
    assert not engine.state()['enabled']
    assert engine.state()['last']['status']=='regression_stopped'


def test_automatic_split_groups_changed_numbers():
    from continuous_learning import automatic_split
    assert automatic_split('wylicz dodanie liczb 3 oraz 5') == automatic_split('wylicz dodanie liczb 17 oraz 29')


def test_previous_accepted_answers_cannot_regress(model, samples):
    previous=json.loads(json.dumps(model))
    bad=json.loads(json.dumps(model));bad['vocabulary']=[]
    report=assess(bad,[r for r in samples if r['split']=='holdout'],previous)
    assert not report['passed']
    assert report['old_regressions']


def test_confirmed_save_can_assign_group_automatically(tmp_path):
    from learning_cases import run
    from continuous_learning import automatic_split
    request={'action':'lesson_add','text':'wylicz dodanie liczb 2 oraz 7','expected':'2+7',
             'reason':'Jawna kontrola poprawnego dodawania','confirmed':True,'auto_assign':True}
    result=run(request,tmp_path/'lessons.sqlite')
    assert result['case']['split']==automatic_split(request['text'])
    assert not result['weights_changed']


def test_out_of_scope_confirmation_is_kept_but_not_assigned(tmp_path):
    from learning_cases import run
    result=run({'action':'lesson_add','text':'Pojęcie geometrii','expected':'2+7',
                'reason':'Osobna lekcja spoza zakresu czytnika','confirmed':True,'auto_assign':True},tmp_path/'lessons.sqlite')
    assert result['case']['status']=='confirmed' and result['case']['split'] is None
    assert result['assignment_note']
