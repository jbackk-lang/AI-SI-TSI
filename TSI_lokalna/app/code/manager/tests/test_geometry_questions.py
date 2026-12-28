import pytest
from geometry_questions import answer

def test_exact_user_question_is_answered_in_full():
 r=answer('Czy każda cięciwa okręgu jest średnicą? Czym różni się koło od okręgu?')
 assert r['status']=='answered';assert len(r['answers'])==2;assert r['answers'][0]['truth'] is False
 w=r['answers'][0]['witness'];assert w['verified'] and w['endpoints_on_circle'] and not w['center_on_chord']
 assert {d['concept'] for d in r['answers'][1]['definitions']}=={'disk','circle'}

def test_reverse_inclusion_and_other_objects():
 assert answer('Czy każda średnica jest cięciwą?')['answers'][0]['truth'] is True
 assert answer('Czy każdy kwadrat jest prostokątem?')['answers'][0]['truth'] is True
 assert answer('Czy każdy prostokąt jest kwadratem?')['answers'][0]['truth'] is False

def test_definition_and_comparison_use_known_meanings():
 assert answer('Co to jest promień?')['answers'][0]['definitions'][0]['concept']=='radius'
 assert answer('Jaka jest różnica między średnicą a cięciwą?')['status']=='answered'

def test_unrecognised_second_question_is_not_silently_dropped():
 r=answer('Czy każda średnica jest cięciwą? Oblicz coś nieznanego?')
 assert r['status']=='partly_answered';assert r['issues']

def test_unknown_relation_does_not_become_false_by_default():
 r=answer('Czy każdy odcinek jest promieniem?');assert r['answers'][0]['truth'] is None

def test_numeric_task_is_not_stolen():assert answer('Dwie liczby mają różnicę 13 i iloczyn 40.') is None
