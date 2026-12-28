import pytest
from geometry_questions import answer

def test_header_and_blank_answers_do_not_hide_questions():
    text='Do każdego z pytań wybierz prawidłową odpowiedź.\nTak, Nie, Tak\na) Czy każda średnica jest cięciwą? ............\nb) Czy każda cięciwa jest średnicą? ............'
    result=answer(text)
    assert result['status']=='answered'
    assert [row['truth'] for row in result['answers']]==[True,False]

@pytest.mark.parametrize('subject,base,property,truth',[
 ('cięciwą','odcinek','którego końce leżą na okręgu',True),
 ('średnicą','odcinek','którego końce leżą na okręgu',False),
 ('średnicą','cięciwę','która przechodzi przez środek okręgu',True),
 ('cięciwą','cięciwę','która przechodzi przez środek okręgu',True),
])
def test_definition_direction(subject,base,property,truth):
    result=answer(f'Czy {subject} nazywamy każdy {base}, {property}?')
    assert result['answers'][0]['truth'] is truth

def test_unknown_tail_is_retained():
    result=answer('Czy cięciwą nazywamy każdy odcinek, którego końce leżą na okręgu i ma długość 3 cm?')
    assert result['status']=='needs_clarification' and result['issues']

def test_unknown_instruction_is_not_removed():
    assert answer('Załóż, że promień jest zerowy. Czy każda średnica jest cięciwą?') is None

@pytest.mark.parametrize('subject,comparison,truth',[
 ('średnica','większa',True),('średnica','mniejsza',False),
 ('promień','większy',False),('promień','mniejszy',False),
])
def test_excluding_diameter_changes_strict_bound(subject,comparison,truth):
    r=answer(f'Czy {subject} okręgu jest {comparison} od każdej cięciwy niebędącej średnicą?')
    assert r['answers'][0]['truth'] is truth
    assert r['answers'][0]['proof']

def test_unsupported_subquestion_does_not_become_complete():
    result=answer('Do każdego z pytań wybierz prawidłową odpowiedź.\na) Czy każda średnica jest cięciwą? ...\nb) Czy figura z rysunku ma pole 7? ...')
    assert result['status']=='partly_answered' and result['issues']
