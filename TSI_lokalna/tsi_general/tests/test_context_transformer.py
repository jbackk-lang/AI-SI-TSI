import pytest
from test_migration import prepare,Assistant

@pytest.fixture(scope='module')
def app(tmp_path_factory):return Assistant(prepare(tmp_path_factory.mktemp('context-transformer')/'app'))

@pytest.mark.parametrize('source,q,label',[
    ('Anna ma mapę.','Czy Anna ma mapę?','T'),
    ('Anna nie ma mapy.','Czy Anna ma mapę?','F'),
    ('Piotr ma mapę.','Czy Anna ma mapę?','U'),
    ('Anna ma mapę. Anna nie ma mapy.','Czy Anna ma mapę?','U'),
    ('Marek nie ma samochodu.','Czy Marek ma samochód?','F'),
    ('Tomasz ma rower.','Czy Tomasz ma rower?','T'),
])
def test_context_in_conversation(app,source,q,label):
    sid='context-'+source
    app.handle(dict(text='Przeczytaj: '+source),sid);r=app.handle(dict(text=q),sid)
    assert r['context_transformer']['state']==label
    assert r['context_transformer']['neural_prediction']==label
    assert r['context_transformer']['audit']=='confirmed'
    assert '„' in r['answer'] and r['source']=='user_text'

def test_existing_sentence_generation_still_used(app):
    sid='old-sentence';app.handle(dict(text='Przeczytaj: Markowi książkę daje Anna.'),sid)
    r=app.handle(dict(text='Komu Anna daje książkę?'),sid)
    assert 'Anna daje książkę Markowi.' in r['answer'] and r['meaning_validation']['state']=='supported'

def test_unparsed_clause_not_dropped(app):
    sid='extra';app.handle(dict(text='Przeczytaj: Anna ma mapę. Jeśli pada deszcz, to Piotr ma bilet.'),sid)
    r=app.handle(dict(text='Czy Anna ma mapę?'),sid)
    assert 'context_transformer' not in r
