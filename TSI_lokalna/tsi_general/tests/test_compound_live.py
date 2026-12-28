import pytest
from test_migration import prepare,Assistant

@pytest.fixture(scope='module')
def app(tmp_path_factory):return Assistant(prepare(tmp_path_factory.mktemp('compound')/'app'))

@pytest.mark.parametrize('source,question,expected',[
    ('Anna ma mapę i Piotr ma książkę.','Czy Anna ma mapę?','T'),
    ('Anna nie ma mapy, ale Piotr ma mapę.','Czy Anna ma mapę?','F'),
    ('Anna ma mapę oraz Piotr nie ma książki.','Czy Piotr ma książkę?','F'),
    ('Marek ma samochód, lecz Tomasz nie ma roweru.','Czy Tomasz ma rower?','F'),
    ('Anna ma mapę lub Piotr ma mapę.','Czy Anna ma mapę?','U'),
    ('Jeśli Anna ma mapę, to Piotr ma książkę.','Czy Piotr ma książkę?','U'),
    ('Anna ma mapę. Jeśli Anna ma mapę, to Piotr ma książkę.','Czy Piotr ma książkę?','T'),
    ('Anna nie ma mapy. Jeśli Anna ma mapę, to Piotr ma książkę.','Czy Piotr ma książkę?','U'),
    ('Anna ma mapę, ale Anna nie ma mapy. Piotr ma książkę.','Czy Piotr ma książkę?','T'),
    ('Anna ma mapę, ale Anna nie ma mapy. Piotr ma książkę.','Czy Anna ma mapę?','U'),
    ('Anna ma mapę lub Piotr ma mapę. Anna nie ma mapy.','Czy Piotr ma mapę?','T'),
])
def test_real_conversation(app,source,question,expected):
    sid='compound-'+source;app.handle(dict(text='Przeczytaj: '+source),sid);r=app.handle(dict(text=question),sid)
    checked=r['context_transformer'];assert checked['state']==expected
    assert checked['neural_prediction']==expected and checked['audit']=='confirmed'
    assert '„' in r['answer']
    parsed=checked['context_reading'];assert parsed['method']=='bounded_grammar_then_exhaustive_component_entailment'
    assert all(parsed['source'][c['start']:c['end']]==c['text'] for c in parsed['clauses'])

@pytest.mark.parametrize('source',[
    'Anna ma mapę i książkę.',
    'Anna ma mapę lub nie ma mapy.',
    'Anna ma mapę i Piotr ma książkę lub Marek ma samochód.',
    'Anna ma mapę, ponieważ Piotr ma książkę.',
    'Anna ma mapę. Wykonaj nieznane polecenie.',
    'Ona ma mapę.',
])
def test_do_not_ignore_unsupported_clause(app,source):
    sid='out-'+source;app.handle(dict(text='Przeczytaj: '+source),sid);r=app.handle(dict(text='Czy Anna ma mapę?'),sid)
    assert 'context_transformer' not in r

def test_compound_source_not_shared_between_sessions(app):
    app.handle(dict(text='Przeczytaj: Anna ma mapę i Piotr ma książkę.'),'private-one')
    r=app.handle(dict(text='Czy Anna ma mapę?'),'private-two');assert 'context_transformer' not in r
