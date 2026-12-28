import sys
from pathlib import Path
import pytest
sys.path.insert(0,str(Path(__file__).resolve().parent))
from test_migration import prepare,Assistant
@pytest.fixture(scope='module')
def app(tmp_path_factory):return Assistant(prepare(tmp_path_factory.mktemp('help')/'app'))
@pytest.mark.parametrize('text',['pomoc','help','/help','/pomoc'])
def test_help_is_documentation_not_execution(app,text):
 r=app.handle({'text':text},'help');assert r['dialogue']['intent']=='help' and 'Shift+Enter' in r['answer'];assert app.store.counts()=={}
def test_topic_filter_and_unknown_topic(app):
 r=app.handle({'text':'pomoc pamięć'},'help');assert 'Zapamiętaj' in r['answer'] and 'całka' not in r['answer']
 assert 'Działy pomocy' in app.handle({'text':'pomoc smoki'},'help')['answer']
def test_help_does_not_destroy_pending_text(app):
 app.handle({'text':'Napisz wiadomość'},'pending');app.handle({'text':'pomoc tekst'},'pending')
 r=app.handle({'text':'Proszę oddzwonić jutro.'},'pending');assert r['answer']=='Proszę oddzwonić jutro.'
