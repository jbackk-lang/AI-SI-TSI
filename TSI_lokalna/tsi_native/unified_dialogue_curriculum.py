"""Authored dialogue teaching and disjoint wording controls; no web training."""
from conversation_frame_reader import tokens
from unified_conversation import fresh_state,update_state,prompt_for

def row(text,goal,roles=()):
    labels=['O']*len(tokens(text));numbers=[i for i,w in enumerate(tokens(text)) if w.isdigit()]
    if len(numbers)!=len(roles):raise ValueError((text,roles))
    for i,role in zip(numbers,roles):labels[i]=role
    return dict(text=text,goal=goal,roles=labels)

TEXTS={
 'greeting':(['Cześć!','Hej, jak się masz?','Dzień dobry, masz chwilę?','Witaj, możemy porozmawiać?'],['Hej! Co u ciebie?','Cześć, masz czas na rozmowę?']),
 'chat':(['Mam ochotę pogadać.','Chcę chwilę porozmawiać.','O czym możemy pogadać?','Opowiedz coś ciekawego.'],['Porozmawiajmy o czymś spokojnym.','Nie mam konkretnego zadania, chcę porozmawiać.']),
 'writing':(['Pomóż mi zacząć opowiadanie.','Napisz początek spokojnej historii.','Chcę napisać opowieść o powrocie do domu.','Zaproponuj dwa zdania tajemniczej historii.'],['Jak rozpocząć historię o starym domu?','Napisz krótki początek opowieści o podróży.']),
 'ask_now':(['O której jest teraz spotkanie?','Jaka godzina obowiązuje po zmianie?','Podaj aktualną godzinę.','Na którą teraz jesteśmy umówieni?'],['O której teraz ma się odbyć?','Która godzina jest obecnie ustalona?']),
 'ask_before':(['Jaka godzina była poprzednio?','Podaj godzinę sprzed zmiany.','Na którą było wcześniej?','A poprzedni termin?'],['A jaka była ta wcześniejsza godzina?','Jaką godzinę zastąpiliśmy nową?']),
 'recall':(['Co pamiętasz z rozmowy?','Podsumuj nasze ustalenia.','Co dotąd ustaliliśmy?','Przypomnij kontekst.'],['Jakie informacje już ode mnie masz?','Co z tej rozmowy zachowałeś?']),
 'relation':(['Czy Ewa jest jego siostrą?','Czy na pewno są rodzeństwem?','Nie wiemy, jak są spokrewnieni.','Czy on jest jej bratem?'],['Skąd wiadomo, że są rodziną?','Czy znamy ich pokrewieństwo?']),
 'no_change':(['Nie zmieniaj godziny na {b}.','Nie przesuwaj spotkania na {b}.','Zostaw termin bez zmian.'],['Nie przenoś go na {b}.','Obecny termin ma pozostać.']),
 'reset':(['Zacznijmy od nowa.','Nowy temat.','Wyczyść kontekst rozmowy.'],['Zakończmy ten temat i zacznijmy nowy.']),
 'web':(['Wyszukaj w internecie informacje o Marsie.','Sprawdź w Wikipedii definicję fotosyntezy.','Znajdź źródło w sieci.'],['Poszukaj w internecie danych o Wenus.']),
 'tool':(['Oblicz pierwiastek z liczby.','Potrzebuję obliczyć całkę.','Policz działanie matematyczne.'],['Rozwiąż równanie matematyczne.']),
 'other':(['Nie rozumiem ostatniego zdania.','Możesz to doprecyzować?','Dzięki za pomoc.','Nie mam tych danych.','Czy możesz podać przykład?'],['Nie wiem, o co chodzi.','Dobrze, dziękuję.'])}
SET=(['Spotkanie jest o {b}.','Ustalmy godzinę {b}.','Teraz zmieniłem termin na {b}.','Zebranie odbędzie się o {b}.'],
     ['Przenieśmy je na godzinę {b}.','Obowiązuje od teraz godzina {b}.'])
CHANGE=(['Spotkanie było o {a}, ale zmieniłem je na {b}.','Najpierw ustaliliśmy {a}. Potem zmieniliśmy na {b}.','Przesunąłem zebranie z {a} na {b}.'],
        ['Wcześniejszy termin to {a}, obecny to {b}.','W planie była godzina {a}; zastąpiła ją {b}.'])
SHIFT=(['Przesuń godzinę o {b}.','Dodaj {b} godziny do terminu.'],['Zmień ustaloną godzinę o {b}.'])

def reader_data():
    out={'train':[],'held_out':[]}
    for split,index,pairs in [('train',0,[(6,8),(8,12),(10,14),(12,16),(16,18),(18,20)]),
                              ('held_out',1,[(3,5),(5,9),(7,11),(13,17)])]:
        for goal,(train,test) in TEXTS.items():
            for template in (train if index==0 else test):
                for a,b in (pairs if '{b}' in template else pairs[:1]):
                    out[split].append(row(template.format(a=a,b=b),goal,['NEW'] if '{b}' in template else []))
        for templates,goal,roles in [(SET,'state_set',['SET']),(CHANGE,'state_change',['OLD','NEW']),(SHIFT,'state_shift',['DELTA'])]:
            for template in templates[index]:
                for a,b in pairs:out[split].append(row(template.format(a=a,b=b),goal,roles))
    assert not {r['text'] for r in out['train']}&{r['text'] for r in out['held_out']}
    return out

def decision(r):
    words=tokens(r['text']);bindings={}
    for word,tag in zip(words,r['roles']):
        if tag!='O':bindings.setdefault(tag,[]).append(int(word))
    return dict(goal=r['goal'],accepted=True,bindings=bindings,confidence=1.,method='training_annotation')

def generator_data(tokenizer=None,reader=None):
    if reader is None:
        from pathlib import Path
        from conversation_frame_reader import ConversationFrameReader
        reader=ConversationFrameReader(Path(__file__).resolve().parent/'unified-conversation-reader-20261024-v2/reader.pt')
    examples=[];episodes=[]
    def transition(state,r):
        observed=reader.read(r['text'])
        updated=update_state(state,r['text'],observed)
        goal=observed['goal'] if observed.get('accepted') else 'other'
        prompt,_=prompt_for(updated,r['text'],goal,tokenizer)
        return updated,prompt,observed
    social=[
      [('Cześć!','greeting','Cześć! O czym chcesz porozmawiać?'),('Mam ochotę pogadać.','chat','Możemy porozmawiać o twoim dniu, pomyśle albo historii. Co wybierasz?')],
      [('Hej, jak się masz?','greeting','Cześć! Jestem gotowy do rozmowy. Co u ciebie?'),('Chcę chwilę porozmawiać.','chat','Jasne. Co ostatnio cię zaciekawiło?')],
      [('Dzień dobry, masz chwilę?','greeting','Dzień dobry! Mam czas. O czym chcesz porozmawiać?')],
      [('Witaj, możemy porozmawiać?','greeting','Witaj! Tak, możemy porozmawiać.')],
      [('Pomóż mi zacząć opowiadanie.','writing','Zacznij od bohatera, miejsca i małej zmiany, która budzi ciekawość.'),('Zaproponuj dwa zdania tajemniczej historii.','writing','Wrócił do domu po wielu latach. Na stole leżał list z jego imieniem.')],
      [('Napisz początek spokojnej historii.','writing','Wieczorem wróciła do rodzinnego miasta. Ulice wyglądały znajomo, ale w jej dawnym oknie paliło się obce światło.')],
      [('Chcę napisać opowieść o powrocie do domu.','writing','Pokaż, co bohater pamięta i co zastaje po powrocie. Taka różnica może rozpocząć historię.')],
      [('O czym możemy pogadać?','chat','Możemy omówić twój pomysł, wspomnienie albo plan. Od czego zaczniemy?')],
      [('Opowiedz coś ciekawego.','chat','Czasem zwykły przedmiot staje się początkiem historii. Wyobraź sobie klucz znaleziony w starym płaszczu.')],
      [('Czy Ewa jest jego siostrą?','relation','Nie mamy informacji o ich pokrewieństwie. Możesz ustalić tę relację w opowieści.')],
      [('Czy na pewno są rodzeństwem?','relation','Nie wiadomo. Sama obecność dwóch osób nie potwierdza, że są rodzeństwem.')],
      [('Nie wiemy, jak są spokrewnieni.','relation','Zachowajmy tę informację jako nieznaną. Nie przypisujmy im pokrewieństwa bez danych.')],
      [('Nie rozumiem ostatniego zdania.','other','Który fragment jest niejasny? Mogę wyjaśnić go prościej.')],
      [('Możesz to doprecyzować?','other','Wskaż proszę fragment, który mam doprecyzować.')],
      [('Dzięki za pomoc.','other','Proszę bardzo. Możemy kontynuować rozmowę.')],
      [('Nie mam tych danych.','other','W takim razie pozostawmy tę część nieznaną i ustalmy, czego jeszcze potrzebujemy.')],
      [('Zacznijmy od nowa.','reset','Zaczynamy nową rozmowę. O czym chcesz porozmawiać?')],
      [('Wyszukaj w internecie informacje o Marsie.','web','To wymaga wyszukania źródła internetowego. Ta ścieżka rozmowy nie wykonała jeszcze wyszukiwania.')],
      [('Potrzebuję obliczyć całkę.','tool','Podaj wzór i zmienną całkowania. Do obliczenia potrzebne są te dane.')],
    ]
    for episode in social:
        state=fresh_state();turns=[]
        for text,goal,answer in episode:
            r=row(text,goal);state,prompt,observed=transition(state,r)
            examples.append(dict(prompt=prompt,answer=answer,kind='dialogue',teaching_goal=goal,reader_decision=observed))
            state['turns'].append(dict(user=text,assistant=answer));turns.append(dict(text=text,goal=goal,answer=answer))
        episodes.append(turns)
    for a,b,c in [(6,8,10),(8,12,14),(10,14,16),(12,16,18),(16,18,20)]:
        for wording in range(3):
            state=fresh_state();turns=[]
            teaching=[(CHANGE[0][wording].format(a=a,b=b),'state_change',['OLD','NEW'],f'Zapisuję zmianę terminu z {a} na {b}.'),
                (TEXTS['ask_now'][0][wording],'ask_now',[],f'Spotkanie jest o {b}.'),
                (TEXTS['ask_before'][0][wording],'ask_before',[],f'Poprzednia godzina to {a}.'),
                (SET[0][wording].format(b=c),'state_set',['SET'],f'Aktualizuję termin na {c}.'),
                (TEXTS['ask_before'][0][wording],'ask_before',[],f'Poprzednia godzina to {b}.'),
                (TEXTS['recall'][0][wording],'recall',[],f'Obecna godzina spotkania to {c}, a poprzednia to {b}.')]
            for text,goal,roles,answer in teaching:
                r=row(text,goal,roles);state,prompt,observed=transition(state,r)
                examples.append(dict(prompt=prompt,answer=answer,kind='dialogue',teaching_goal=goal,reader_decision=observed))
                state['turns'].append(dict(user=text,assistant=answer));turns.append(dict(text=text,goal=goal,answer=answer))
            episodes.append(turns)
    return dict(train=examples,episodes=episodes)
