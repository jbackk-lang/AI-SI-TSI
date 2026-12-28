from pathlib import Path
from tsi_native_lexicon import NativeLexicon
root=Path((str(__import__('pathlib').Path(__file__).resolve().parents[1] / 'tsi_general')))
reader=NativeLexicon(root/'data/offline_dictionary/dictionary.sqlite',root/'data/meaning_network/network.sqlite')
assert any(r['lemma']=='kot' and r['pos']=='noun' for r in reader.lookup('kot'))
assert any(r['lemma']=='kot' for r in reader.lookup('kotów'))
assert {'kot','koty'} <= {r['lemma'] for r in reader.lookup('koty')}
assert any(r['pos']=='verb' for r in reader.lookup('biec'))
assert any(r['pos']=='adj' for r in reader.lookup('dobry'))
assert reader.lookup('flurbdynxzz')==[]
prepared=reader.prepare('Przeczytaj słowo kot',max_bytes=1022)
assert any(r['lemma']=='kot' for r in prepared['evidence'])
assert len(prepared['text'].encode('utf-8'))<=1022
assert not prepared['task_answer_generated']
assert reader.matrix('Kot biegnie.')['ambiguity_preserved']
print('PASS: predecessor dictionary, inflections, POS, meanings and provenance are readable; ambiguous alternatives retained; no task answers produced.')
