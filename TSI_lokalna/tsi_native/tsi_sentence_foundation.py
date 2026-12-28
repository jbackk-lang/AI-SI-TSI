"""Small sentence-production lesson, not a general conversation benchmark."""
def sentence_lessons():
    intents=[
        ('greeting','Cześć!', ['Cześć','Hej','Witaj','Dzień dobry','Przywitaj się','Powiedz cześć'],['Hej, TSI','Witam cię'],['Cześć, TSI!','Hej, witaj!']),
        ('identity','Jestem TSI.', ['Kim jesteś?','Jak się nazywasz?','Przedstaw się','Powiedz, kim jesteś','Podaj swoją nazwę','Jak masz na imię?'],['Jak na ciebie mówić?','Przedstaw mi się'],['Kto ze mną rozmawia?','Jaka jest twoja nazwa?']),
        ('missing_time','Podaj termin spotkania.', ['Kiedy jest spotkanie?','O której mam spotkanie?','Kiedy się spotykamy?','Podaj godzinę mojego spotkania','Jaki jest termin spotkania?','O której odbędzie się spotkanie?'],['Kiedy zaczyna się moje spotkanie?','Jaka jest godzina spotkania?'],['O której godzinie jest moje spotkanie?','Znasz termin naszego spotkania?']),
        ('missing_angles','Podaj znane kąty.', ['Oblicz kąt trójkąta','Policz kąt w trójkącie','Wyznacz brakujący kąt','Jaki jest trzeci kąt trójkąta?','Oblicz trzeci kąt','Policz brakujący kąt trójkąta'],['Wylicz trzeci kąt trójkąta','Ile wynosi brakujący kąt?'],['Pomóż obliczyć kąt trójkąta','Chcę znać trzeci kąt trójkąta']),
    ]
    data={name:[] for name in ('train','dev','held')}
    for intent,answer,train,dev,held in intents:
        for split,texts in [('train',train),('dev',dev),('held',held)]:
            data[split]+=[dict(id=f'{split}-{intent}-{i}',intent=intent,text=text,answer=answer) for i,text in enumerate(texts)]
    assert not ({r['text'] for r in data['train']}&{r['text'] for r in data['dev']+data['held']})
    return data
