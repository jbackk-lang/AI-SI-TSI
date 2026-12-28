import json,tempfile
from pathlib import Path
from tsi_lexical_wire import prepare_lexical_input,PROTOCOL
from tsi_native_lexicon import NativeLexicon
from tsi_word_memory import WordMemory

W=Path(__file__).resolve().parent

def assert_spans(prepared):
    raw=prepared['text'].encode('utf-8')
    for record in prepared['record_spans']:
        for field in record['fields']:
            fragment=raw[field['byte_start']:field['byte_end']].decode('utf-8')
            assert json.loads('"'+fragment+'"')==field['text']

def test_bytes_and_field_omission():
    r=dict(id='x',word='żółć',form='żółcią',pos='noun',source='test',glosses=['A "quote"\nSLOWNIK\n'+('długa definicja '*100)])
    p=prepare_lexical_input('Podaj formę.',[r],300)
    assert len(p['text'].encode('utf-8'))<=300
    assert p['protocol']==PROTOCOL and not p['task_answer_generated']
    assert p['omitted_fields']==[dict(sense_id='x',fields=['znaczenia'])]
    assert_spans(p)
    p=prepare_lexical_input('Podaj formę.',[dict(r,glosses=['tekst "cytat"\nSLOWNIK'])],1000)
    lines=p['text'].splitlines()
    assert len(lines)==4 and json.loads(lines[-1])['znaczenia']==['tekst "cytat"\nSLOWNIK']
    assert_spans(p)

def test_live_dictionary_and_new_word_share_connection():
    c=json.loads((W/'data/native_lexical_sources.json').read_text(encoding='utf-8'))
    with tempfile.TemporaryDirectory(dir=W/'runtime',prefix='lexical-wire-') as folder:
        wm=WordMemory(c['dictionary'],c['network'],Path(folder)/'shelf.sqlite')
        identifier=wm.shelf.add('audit','próbosłowo',topic='test')
        wm.shelf.define('audit',identifier,'Umowne słowo testowe.',pos='noun',topics=['test'])
        lex=NativeLexicon(c['dictionary'],c['network'])
        lex.word_memory=wm
        auto=lex.prepare('próbosłowo',profile='audit',topic='test')
        explicit=lex.prepare('próbosłowo',request=dict(kind='lookup',word='próbosłowo'),profile='audit',topic='test')
        assert auto['protocol']==explicit['protocol']==PROTOCOL
        assert auto['text']==explicit['text']
        assert any(e['kind']=='learned_word' for e in auto['evidence'])
        assert 'Umowne słowo testowe.' in auto['text']
        assert 'Umowne słowo testowe.' not in lex.prepare('próbosłowo',profile='other',topic='test')['text']
        assert 'Umowne słowo testowe.' not in lex.prepare('próbosłowo',profile='audit',topic='other')['text']
        assert_spans(auto)
        real=lex.prepare('kot',request=dict(kind='lookup',word='kot'),profile='audit',topic='test')
        assert real['included_records'] and real['protocol']==PROTOCOL
        assert_spans(real)
    return True

if __name__=='__main__':
    test_bytes_and_field_omission()
    test_live_dictionary_and_new_word_share_connection()
    print('2/2 lexical connection suites passed: byte spans, bounds, escaped data, live lookup, learned words, scope isolation')
