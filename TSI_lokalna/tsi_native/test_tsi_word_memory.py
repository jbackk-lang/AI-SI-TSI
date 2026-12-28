import hashlib,json,tempfile
from pathlib import Path
import torch
from tsi_word_memory import WordMemory
from tsi_clean_core import CleanTSI,BOS,SEP,encode,decode

W=Path(__file__).resolve().parent
c=json.loads((W/'data/native_lexical_sources.json').read_text(encoding='utf-8'))
torch.set_num_threads(1)
with tempfile.TemporaryDirectory(prefix='word-memory-check-',dir=W) as temp:
    path=Path(temp)/'words.sqlite'
    memory=WordMemory(c['dictionary'],c['network'],path)
    assert {'kot','koty'}<={r['word'] for r in memory.lookup('koty')['records']}
    identifier=memory.shelf.add('test','gliptestzz',topic='lesson')
    memory.shelf.define('test',identifier,'Małe narzędzie do ćwiczeń.',pos='noun',topics=['narzędzia'])
    records=memory.lookup('gliptestzz','test','lesson')['records']
    assert len(records)==1 and records[0]['kind']=='learned_word' and records[0]['pos']=='noun'
    restarted=WordMemory(c['dictionary'],c['network'],path)
    assert restarted.lookup('gliptestzz','test','lesson')['records']==records
    assert not restarted.lookup('gliptestzz','other','lesson')['records']
    assert not restarted.lookup('gliptestzz','test','other')['records']
    assert any(r['word']=='gliptestzz' for r in memory.group('pos','noun',3,profile='test',topic='lesson')['records'])
    assert memory.group('topic','narzędzia',3,profile='test',topic='lesson')['records'][0]['word']=='gliptestzz'
    public=memory.group('pos','noun',3)
    assert public['records'] and all(r['pos']=='noun' and r['source'] and r['path'] for r in public['records'])
    assert all(r['word']!='gliptestzz' for r in public['records'])
    prepared=memory.prepare('Wypisz trzy rzeczowniki.',dict(kind='group',field='pos',value='noun',limit=3),256)
    assert len(prepared['included_records'])>=3 and not prepared['omitted_record_ids']
    assert len(prepared['text'].encode('utf-8'))<=256
    for invalid in [dict(kind='group',field='SQL',value='noun'),dict(kind='lookup',word='kot',answer='kot'),dict(kind='lookup')]:
        try:memory.retrieve(invalid)
        except ValueError:pass
        else:raise AssertionError('Invalid tool request accepted')
    long_id=memory.shelf.add('test','longtestzz',topic='lesson')
    memory.shelf.define('test',long_id,'x'*1000)
    try:memory.prepare('Odczytaj.',dict(kind='lookup',word='longtestzz'),256,'test','lesson')
    except ValueError:pass
    else:raise AssertionError('Evidence was silently omitted in full')
    unconfigured=CleanTSI(width=16,heads=2,encoder_layers=1,decoder_layers=1)
    try:unconfigured.source_tokens('kot',dict(kind='lookup',word='kot'))
    except ValueError:pass
    else:raise AssertionError('Unconfigured tool was silently ignored')
    m=CleanTSI(width=32,heads=4,encoder_layers=1,decoder_layers=1,timdr_encoder=True,
        logic_layout=True,lexical_context=True,lexical_context_bytes=256).eval()
    m.lexical_memory.word_memory=memory
    scope=dict(profile='test',topic='lesson')
    tokens=m.source_tokens('Jakie to słowo?',dict(kind='lookup',word='gliptestzz'),scope)
    assert 'gliptestzz' in decode(tokens) and 'Małe narzędzie' in decode(tokens)
    assert m.last_lexical_evidence['included_records'][0]['kind']=='learned_word'
    output=m(torch.tensor([[BOS]+tokens+[SEP]]),torch.tensor([[BOS]+encode('gliptestzz')]))
    output.square().mean().backward()
    assert m.encoder.layers[0].linear1.weight.grad.norm()>0
    assert m.decoder.layers[0].multihead_attn.in_proj_weight.grad.norm()>0
    assert m.source_tokens('LOGIC binary NOT T')==encode('LOGIC binary NOT T')
    try:m.source_tokens('LOGIC binary NOT T',dict(kind='lookup',word='kot'))
    except ValueError:pass
    else:raise AssertionError('Lexical tool changed formal task')
    memory.shelf.undo('test',identifier)
    assert not memory.lookup('gliptestzz','test','lesson')['records']
report=dict(existing_new_word_buffer_reused=True,shared_dictionary_and_learned_word_schema=True,
    saved_word_recalled_after_restart=True,profile_and_topic_isolation=True,undo=True,
    pos_and_topic_groups=True,inflection_ambiguity_preserved=True,
    real_memory_records_reach_encoder=True,encoder_and_decoder_gradients=True,
    formal_input_unchanged=True,task_answers_not_substituted=True,
    training_performed=False,language_mastery_claimed=False)
(W/'SPRAWDZIAN_WSPOLNEJ_PAMIECI_SLOW_TSI_20261027.json').write_text(json.dumps(report,indent=2),encoding='utf-8')
print(json.dumps(report),flush=True)
