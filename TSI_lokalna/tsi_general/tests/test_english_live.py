import pytest
from test_migration import prepare,Assistant

@pytest.fixture(scope='module')
def app(tmp_path_factory):return Assistant(prepare(tmp_path_factory.mktemp('english')/'app'))

@pytest.mark.parametrize('source,q,state,phrase',[
    ('Anna has a map.','Does Anna have a map?','T','Yes. Anna has a map.'),
    ('John does not have a car.','Does John have a car?','F','No. John does not have a car.'),
    ("John doesn't have a car.",'Does John have a car?','F','No. John does not have a car.'),
    ('John doesn’t have a car.','Does John have a car?','F','No. John does not have a car.'),
    ('Anna has a map but Piotr does not have a book.','Does Piotr have a book?','F','No. Piotr does not have a book.'),
    ('Anna has a map or Piotr has a map.','Does Anna have a map?','U','does not establish'),
    ('If Anna has a map, then Piotr has a book.','Does Piotr have a book?','U','does not establish'),
    ('Anna has a map. If Anna has a map, Piotr has a book.','Does Piotr have a book?','T','Yes. Piotr has a book.'),
    ('Anna has a map. If Anna has a map then Piotr has a book.','Does Piotr have a book?','T','Yes. Piotr has a book.'),
    ('Anna has a map but Anna does not have a map.','Does Anna have a map?','U','conflicting information'),
    ('Anna has an umbrella.','Does Anna have an umbrella?','T','Yes. Anna has an umbrella.'),
    ('Anna has water.','Does Anna have water?','T','Yes. Anna has water.'),
    ('Anna has a bike.','Does Anna have a bicycle?','T','Yes. Anna has a bicycle.'),
])
def test_english_read_and_response(app,source,q,state,phrase):
    sid='en-'+source;r=app.handle(dict(text='Read: '+source),sid);assert 'I have read' in r['answer']
    r=app.handle(dict(text=q),sid);checked=r['context_transformer']
    assert checked['state']==state and checked['neural_prediction']==state and checked['language']=='en'
    assert phrase in r['answer'] and '„' in r['answer']

@pytest.mark.parametrize('prefix,source,q,state,language',[
    ('Przeczytaj: ','Anna nie ma mapy.','Does Anna have a map?','F','en'),
    ('Read: ','Anna does not have a map.','Czy Anna ma mapę?','F','pl'),
    ('Read: ','Anna has a map, ale Piotr nie ma książki.','Does Piotr have a book?','F','en'),
    ('Przeczytaj: ','Anna ma rower.','Does Anna have a bike?','T','en'),
])
def test_shared_semantics_across_languages(app,prefix,source,q,state,language):
    sid='cross-'+source;app.handle(dict(text=prefix+source),sid);r=app.handle(dict(text=q),sid)
    assert r['context_transformer']['state']==state and r['context_transformer']['language']==language

@pytest.mark.parametrize('source,q',[
    ('Anna has a map and a book.','Does Anna have a map?'),
    ('She has a map.','Does Anna have a map?'),
    ('Anna has a map.','Does Anna have an map?'),
    ('Anna has a elephant.','Does Anna have a map?'),
    ('Anna has a map.','Does Anna have a qzxxvnn?'),
    ('Anna has a water.','Does Anna have water?'),
    ('Anna has maps.','Does Anna have a map?'),
    ('Anna has a map because Piotr has a book.','Does Anna have a map?'),
    ('Anna has a map.','Does Anna have the map?'),
    ('Anna has the map.','Does Anna have a map?'),
])
def test_unsupported_input_is_english_clarification(app,source,q):
    sid='unknown-'+source+q;app.handle(dict(text='Read: '+source),sid);r=app.handle(dict(text=q),sid)
    assert 'context_transformer' not in r and r['status']=='needs_clarification'
    assert r['answer'].startswith('I could not')

def test_english_pending_text_and_session_isolation(app):
    r=app.handle(dict(text='Read:'),'pending-en');assert r['answer']=='Paste the text you want me to read.'
    r=app.handle(dict(text='Anna has a map.'),'pending-en');assert 'I have read' in r['answer']
    assert app.handle(dict(text='Does Anna have a map?'),'pending-en')['context_transformer']['state']=='T'
    other=app.handle(dict(text='Does Anna have a map?'),'other-en')
    assert 'context_transformer' not in other and other['answer'].startswith('I need a source')
