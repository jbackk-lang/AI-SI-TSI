from pathlib import Path
import pytest,json
from test_migration import prepare,Assistant
from english_lexicon import noun

@pytest.fixture(scope='module')
def app(tmp_path_factory):return Assistant(prepare(tmp_path_factory.mktemp('dictionary')/'app'))

@pytest.mark.parametrize('word,article',[
    ('telescope','a'),('microscope','a'),('guitar','a'),('thermometer','a'),
    ('spaceship','a'),('hour','an'),('university','a'),('dog','a'),('bank','a'),('automobile','an'),
])
def test_new_words_and_phonetic_articles(app,word,article):
    sid='dict-'+word;app.handle(dict(text=f'Read: Anna has {article} {word}.'),sid)
    r=app.handle(dict(text=f'Does Anna have {article} {word}?'),sid)
    assert r['context_transformer']['state']=='T' and r['context_transformer']['neural_prediction']=='T'
    assert r['answer'].startswith('Yes. Anna has')
    assert r['context_transformer']['english_lexical_evidence']

@pytest.mark.parametrize('word,article',[('hour','a'),('university','an'),('automobile','a')])
def test_wrong_article_explains_specific_word(app,word,article):
    sid='wrong-'+word;app.handle(dict(text=f'Read: Anna has {article} {word}.'),sid)
    r=app.handle(dict(text=f'Does Anna have {article} {word}?'),sid)
    assert 'context_transformer' not in r and word in r['answer'] and 'article' in r['answer']

@pytest.mark.parametrize('source,q,language',[
    ('Read: Anna has an automobile.','Does Anna have a car?','en'),
    ('Read: Anna has an automobile.','Czy Anna ma samochód?','pl'),
    ('Przeczytaj: Anna ma samochód.','Does Anna have an automobile?','en'),
    ('Read: Anna has an auto.','Does Anna have a motorcar?','en'),
])
def test_verified_single_sense_synonyms(app,source,q,language):
    sid='syn-'+source;app.handle(dict(text=source),sid);r=app.handle(dict(text=q),sid)
    assert r['context_transformer']['state']=='T' and r['context_transformer']['language']==language

def test_ambiguous_word_has_no_automatic_sense_selection():
    bank=noun('bank','a');assert bank['status']=='ready' and bank['mode']=='lexical_identity_only'
    assert bank['concept']=='en:lexeme:bank' and bank['sense_count']>1

def test_hypernym_is_not_silently_treated_as_identical(app):
    app.handle(dict(text='Read: Anna has a spyglass.'),'hypernym')
    r=app.handle(dict(text='Does Anna have a telescope?'),'hypernym')
    assert r['context_transformer']['state']=='U'

@pytest.mark.parametrize('word,lemma',[('children','child'),('telescopes','telescope')])
def test_morphology_identifies_inflected_noun(word,lemma):
    r=noun(word,'a');assert r['status']=='inflected' and lemma in r['lemmas']

def test_corrupt_dictionary_stops_lookup(tmp_path):
    (tmp_path/'english_wordnet.json').write_text('{}')
    (tmp_path/'english_wordnet.manifest.json').write_text(json.dumps(dict(bytes=2,sha256='0'*64)))
    assert noun('telescope','a',tmp_path)['status']=='unavailable'

def test_unknown_word_clarification_identifies_it(app):
    app.handle(dict(text='Read: Anna has a qzxxvnn.'),'unknown-word')
    r=app.handle(dict(text='Does Anna have a qzxxvnn?'),'unknown-word')
    assert 'qzxxvnn' in r['answer'] and 'dictionary' in r['answer'] and 'context_transformer' not in r
