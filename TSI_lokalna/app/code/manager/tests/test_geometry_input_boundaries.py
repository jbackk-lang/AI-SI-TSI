import pytest
from geometry_stories import run

def test_flattened_table_never_becomes_a_sum():
    text='Uzupełnij tabelę.\ntabela\nDługość boku kwadratu\nObwód kwadratu\n5 cm\n32 dm\n10 m\n160 cm\n25 dm\n64 m'
    r=run({'text':text})
    assert r['status']=='needs_clarification' and not r['results']
    assert r['frame']['issues'][0]['field']=='table_layout'

def test_table_diagnostic_reaches_story_pipeline(tmp_path):
    from text_model import run_story
    r=run_story('Uzupełnij tabelę. Długość boku kwadratu. Obwód kwadratu. 5 cm 32 dm 10 m.',tmp_path)
    assert r['status']=='needs_clarification' and r['task_kind']=='geometry_quantities'
    assert r['frame']['issues'][0]['field']=='table_layout'

@pytest.mark.parametrize('data',['5 cm\n32 dm\n10 m','5 cm 5 cm','5 mm 3 cm'])
def test_independent_lengths_not_silently_added(data):
    r=run({'text':'Oblicz pole kwadratu o boku '+data+'.'})
    assert r['status']=='needs_clarification' and not r['results']

def test_valid_descending_compound_length_still_works():
    r=run({'text':'Oblicz obwód kwadratu o boku 1 m 2 dm 3 cm 4 mm.'})
    assert r['status']=='solved' and r['results'][0]['solutions'][0]['exact']=='617/125'

def test_drawing_plus_calculation_is_partial():
    r=run({'text':'Narysuj w zeszycie prostokąt o bokach długości 3 cm i 4 cm. Oblicz jego obwód.'})
    assert r['status']=='partly_answered' and not r['verified'] and r['calculation_verified']
    assert r['results'][0]['solutions'][0]['exact']=='14' and r['unfulfilled_goals']

def test_same_calculation_without_drawing_is_complete():
    r=run({'text':'Prostokąt o bokach długości 3 cm i 4 cm. Oblicz jego obwód.'})
    assert r['status']=='solved' and r['verified']
