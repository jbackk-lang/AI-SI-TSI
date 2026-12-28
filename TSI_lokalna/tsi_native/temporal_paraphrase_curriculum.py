"""Temporal roles across wording variants, with preregistered separate tests."""
from collections import Counter
from logic_reference import resolve

TRAIN_PAIRS=((6,16),(12,21),(4,17))
TEST_PAIRS=((5,22),(3,15))
TRAIN_STORIES=(
    'Spotkanie było zaplanowane na {a}, ale zmieniono godzinę na {b}.',
    'Najpierw ustalono spotkanie na godzinę {a}. Potem zmieniono termin na godzinę {b}.',
    'Początkowo spotkanie miało być o {a}. Po zmianie planu odbędzie się o {b}.',
)
TEST_STORIES=(
    'W starym planie spotkanie wpisano na {a}. Nowy plan wyznacza godzinę {b}.',
    'Spotkanie przesunięto z godziny {a} na godzinę {b}.',
)
QUESTIONS={
    'current_time':('O której jest teraz spotkanie?','Jaka jest aktualna godzina spotkania?'),
    'previous_time':('Jaka była poprzednia godzina spotkania?','Na którą godzinę planowano spotkanie przed zmianą?'),
}
TEST_QUESTIONS={
    'current_time':'Podaj godzinę obowiązującą po zmianie.',
    'previous_time':'Podaj godzinę obowiązującą przed zmianą.',
}
def row(a,b,role,template,question):
    frame={'facts':[{'kind':'time_event','value':a},{'kind':'time_event','value':b}], 'query':{'kind':role}}
    return dict(prompt=template.format(a=a,b=b)+' Ola ma niebieski plecak. '+question,
                answer=resolve(frame)['answer'],kind='fact',frame=frame,old=a,new=b,role=role)
def build():
    # Each minibatch contains opposing roles and both directions of the change.
    batches=[]
    for a,b in TRAIN_PAIRS:
        for template in TRAIN_STORIES:
            for q in range(2):
                batches.append([row(x,y,role,template,QUESTIONS[role][q])
                    for x,y in ((a,b),(b,a)) for role in QUESTIONS])
    train=[r for batch in batches for r in batch]
    test=[row(x,y,role,template,TEST_QUESTIONS[role])
        for a,b in TEST_PAIRS for x,y in ((a,b),(b,a))
        for template in TEST_STORIES for role in QUESTIONS]
    assert len(train)==72 and len(test)==16
    assert not {r['prompt'] for r in train}&{r['prompt'] for r in test}
    assert not set(sum(TRAIN_PAIRS,()))&set(sum(TEST_PAIRS,()))
    for batch in batches:
        assert Counter(r['role'] for r in batch)==dict(current_time=2,previous_time=2)
        assert len(set(Counter(r['answer'] for r in batch).values()))==1
    return dict(training=train,batches=batches,test=test,audit=dict(
        train=72,test=16,roles_balanced=True,inverse_pairs_each_batch=True,
        held_numbers_disjoint=True,held_story_templates_disjoint=True,
        held_questions_disjoint=True,reference_or_hint_in_test=False))

if __name__=='__main__':
    import json
    print(json.dumps(build()['audit']))
