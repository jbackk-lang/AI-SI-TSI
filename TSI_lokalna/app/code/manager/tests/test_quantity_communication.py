import pytest
from quantity_communication import dataset,parse,semantic,UNITS,ENTITIES
@pytest.mark.parametrize('row',dataset(),ids=lambda r:str(r['id']))
def test_teacher_roundtrip(row):
 assert parse(row['text'])['meaning']==row['meaning']
@pytest.mark.parametrize('text',[
 'promień wynosi 3 kg.', 'masa wynosi 3 cm.', 'promień wynosi 3 cm i 7 m.',
 'promień nie nie wynosi 3 cm.', 'nie brakuje promienia. podaj promień w cm.',
 'promień wynosi 3 cm albo 7 cm.', 'promień wynosi 3 cm, a wysokość 7 m.',
 'promień wynosi 3 cm bo wysokość wynosi 7 cm.', 'promień wynosi 3 cm z wyjątkiem koła.',
 'promień wynosi -3 cm.', 'promień wynosi 300 cm.', 'promień wynosi 3 cm².',
 'ile wynosi promień w kg?', 'podaj wartość masy w m/s.', 'pole wynosi 3 m³.'])
def test_no_silent_dropping_or_dimension_confusion(text):
 assert parse(text)['status']=='needs_clarification'
def test_opposite_is_not_same():
 a=parse('Promień wynosi 3 cm.');b=parse('Promień nie wynosi 3 cm.')
 assert a['status']==b['status']=='analyzed'
 assert a['meaning']['mode']!=b['meaning']['mode']
def test_split_is_disjoint_and_labels_covered():
 rows=dataset();train=[r for r in rows if r['split']=='train']
 assert len({r['text'] for r in rows})==len(rows)
 for i in range(5):assert {r['slots'][i] for r in rows}<={r['slots'][i] for r in train}
 assert {r['split'] for r in rows}=={'train','validation','test'}
