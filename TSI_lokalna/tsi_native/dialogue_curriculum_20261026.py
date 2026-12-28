"""Authored multi-turn supervision; templates are data builders, never runtime rules."""
from unified_conversation import fresh_state,update_state
from adaptive_conversation_context import build_prompt

NAMES={'train':['Ania','Janek','Sara','Tomek','Nina','Paweł','Basia','Igor','Maja','Kamil','Iga','Leon'],
       'dev':['Dorota','Wiktor'],'held':['Celina','Artur']}
CITIES={'train':['Krakowa','Gdańska','Poznania','Lublina','Warszawy','Łodzi'],'dev':['Opola'],'held':['Olsztyna']}
DAYS=[('poniedziałek','w poniedziałek'),('wtorek','we wtorek'),('środa','w środę'),('czwartek','w czwartek'),('piątek','w piątek')]
QUESTIONS={
 'train':('Nazywam się {name}. Wyjazd do {city} planuję {old}.','Przypomnij cel mojej podróży.','Poprawka: jadę {new}, a nie {old}.','Jaki termin obowiązuje po poprawce?','Czy poprzedni termin nadal obowiązuje?','Podsumuj moje ustalenia.'),
 'dev':('Mam na imię {name}. Zamierzam wybrać się do {city} {old}.','Dokąd się wybieram?','Zmienię dzień wyjazdu: {new} zamiast {old}.','Który termin jest aktualny?','Czy mam jeszcze trzymać się wcześniejszego dnia?','Przypomnij imię, miasto i nowy dzień.'),
 'held':('Tutaj {name}. Pojadę do {city} {old}.','Przypomnisz mi miejsce wyjazdu?','Aktualizacja planu: wyjazd będzie {new}; {old} odpada.','Po tej zmianie kiedy mam jechać?','Czy wcześniejszy dzień wyjazdu pozostaje ważny?','Co teraz wiesz o moim planie i imieniu?')}

def travel(split):
 episodes=[];count=48 if split=='train' else 8
 for i in range(count):
  name=NAMES[split][i%len(NAMES[split])];city=CITIES[split][(i//2)%len(CITIES[split])];a=DAYS[i%5];b=DAYS[(i+1+i//5)%5]
  if a==b:b=DAYS[(i+2)%5]
  values=dict(name=name,city=city,old=a[1],new=b[1]);questions=[q.format(**values) for q in QUESTIONS[split]]
  answers=[f'Masz na imię {name}. Planujesz wyjazd do {city} {a[1]}.',f'Wybierasz się do {city}.',f'Aktualny wyjazd jest {b[1]}. Cel pozostaje ten sam.',f'Wyjazd odbędzie się {b[1]}.',f'Nie. Obowiązuje wyjazd {b[1]}, a nie {a[1]}.',f'Masz na imię {name}. Jedziesz do {city} {b[1]}.']
  turns=list(zip(questions,answers))
  # A second update makes the answer to the same yes/no wording become true.
  if i%2==0:
   turns[-2]=(f'Czy wyjazd jest {b[1]}?',f'Tak. Aktualny termin to {b[0]}.')
  episodes.append(dict(id=f'{split}-travel-{i}',topic='plan_and_correction',turns=turns))
 return episodes

def stories(split):
 themes=[('mapie','mapę','mapa','znaleźć drogę','Mapa prowadzi do starego domu.'),('liście','list','list','odnaleźć nadawcę','Na kopercie nie ma adresu.'),('kluczu','klucz','klucz','otworzyć drzwi','Za drzwiami słychać śmiech.'),('latarni','latarnię','latarnia','pomóc wędrowcom','Światło wskazuje bezpieczną drogę.')]
 count=24 if split=='train' else 4;episodes=[]
 for i in range(count):
  name=NAMES[split][i%len(NAMES[split])];theme,obj,nom,goal,last=themes[i%len(themes)]
  q1=(f'Chcę stworzyć historię o {theme}. Pomożesz mi ją zacząć?' if split=='train' else f'Jak rozpocząć opowieść o {theme}?')
  q2=f'Bohater ma na imię {name}. Jego cel to {goal}.'
  q3='Napisz trzy krótkie zdania otwierające historię.' if split=='train' else 'Ułóż teraz początek tej historii w trzech zdaniach.'
  q4='Wyjaśnij, po co taki początek.' if split=='train' else 'Jak ten początek łączy się z podanym celem?'
  if split=='held':q1=f'Potrzebuję pomysłu na historię o {theme}.';q3='Zapisz sam początek, dokładnie trzy zdania.';q4='Jaki cel pełni ten fragment?'
  episodes.append(dict(id=f'{split}-story-{i}',topic='story_and_explanation',turns=[(q1,f'Zacznij od bohatera, który znajduje {obj}. Daj mu cel i przeszkodę.'),(q2,f'Połącz znalezisko z tym celem. Bohater powinien wykonać pierwszy krok.'),(q3,f'Na stole leży {nom}. {name} chce {goal}. {last}'),(q4,f'Początek pokazuje znalezisko oraz cel bohatera. Ostatnie zdanie zachęca do dalszego czytania.')]))
 return episodes

def practical(split):
 foods=[('ryż','warzywa','ryż z warzywami'),('makaron','pomidory','makaron z pomidorami'),('ziemniaki','marchew','zupę warzywną'),('płatki','jabłka','owsiankę z jabłkami')]
 episodes=[];count=24 if split=='train' else 4
 for i in range(count):
  a,b,dish=foods[i%4]
  q=['Chcę przygotowywać proste posiłki. Od czego zacząć?',f'Mam {a} i {b}. Co z nich zrobić?','Nie jem mięsa. Czy to zmienia propozycję?','Mam bardzo mało czasu. Uprość pomysł.','Wyjaśnij, dlaczego ten pomysł pasuje do moich potrzeb.']
  if split!='train':q[0]='Jak zacząć samodzielne gotowanie bez skomplikowanych przepisów?';q[3]='Zaproponuj najprostszą wersję, bo się spieszę.'
  if split=='held':q=['Chcę samodzielnie robić łatwe posiłki. Co radzisz na start?',f'Do dyspozycji mam {a} i {b}. Zaproponuj danie.','Pamiętaj, moja dieta jest bez mięsa. Czy propozycja pasuje?','Zależy mi na małej liczbie czynności. Co uprościć?','Uzasadnij wybór wobec mojej diety i czasu.']
  answers=['Wybierz proste danie z kilku składników. Na początek wystarczy jeden sprawdzony przepis.',f'Możesz przygotować {dish}. Zacznij od umycia i przygotowania składników.','Nie trzeba dodawać mięsa. Zostańmy przy wersji roślinnej.',f'Przygotuj {dish} bez dodatkowych składników. Użyj jednego garnka, jeśli przepis na to pozwala.','Pomysł wykorzystuje dostępne składniki, nie wymaga mięsa i ogranicza liczbę czynności.']
  episodes.append(dict(id=f'{split}-practical-{i}',topic='preferences_and_reasoning',turns=list(zip(q,answers))))
 return episodes

def explanations(split):
 topics=[('programowanie','Programowanie to tworzenie instrukcji dla komputera.','Program obliczający sumę dwóch liczb jest prostym przykładem.'),('algorytm','Algorytm to uporządkowany sposób wykonania zadania.','Przepis z kolejnymi krokami jest przykładem algorytmu.'),('fakt','Fakt można sprawdzić na podstawie dowodów.','Zdanie o zmierzonej długości stołu można sprawdzić pomiarem.'),('opinia','Opinia wyraża ocenę albo przekonanie.','Zdanie, że film jest ciekawy, wyraża ocenę.'),('przyczyna','Przyczyna to coś, co prowadzi do skutku.','Naciśnięcie przycisku może spowodować włączenie lampy.'),('skutek','Skutek to wynik zdarzenia albo działania.','Zapalenie lampy może być skutkiem naciśnięcia przycisku.')]
 episodes=[]
 for i in range(18 if split=='train' else 6):
  word,definition,example=topics[i%6]
  q1=f'Wyjaśnij pojęcie: {word}.' if split=='train' else f'Co rozumiesz przez pojęcie {word}?'
  questions=[q1,'Powiedz to prostszymi słowami.','Podaj konkretny przykład.','Teraz wróć do definicji i powiąż ją z przykładem.']
  if split=='held':questions=[f'Jak wytłumaczysz komuś słowo {word}?','Opisz to jaśniej.','Zilustruj to jednym przykładem.','Jak przykład odpowiada wyjaśnieniu?']
  episodes.append(dict(id=f'{split}-explain-{i}',topic='explanation_and_followup',turns=list(zip(questions,[definition,definition,example,f'{definition} {example}']))))
 return episodes

def build(tokenizer,reader,role_tokens=False,max_tokens=300):
 result={};audit={}
 for split in ('train','dev','held'):
  rows=[];episodes=travel(split)+stories(split)+practical(split)+explanations(split);skipped=[]
  for episode in episodes:
   state=fresh_state()
   for i,(user,answer) in enumerate(episode['turns']):
    decision=reader.read(user);state=update_state(state,user,decision);goal=decision['goal'] if decision.get('accepted') else 'other'
    try:
     prompt,budget=build_prompt(state,user,goal,tokenizer,max_tokens=max_tokens,role_tokens=role_tokens)
     current={**state,'turns':[]};query,_=build_prompt(current,user,goal,tokenizer,max_tokens=max_tokens)
    except ValueError:
     skipped.append((episode['id'],i,'context_overflow'));continue
    if budget['omitted_whole_turns']:
     skipped.append((episode['id'],i,'whole_context_not_retained'))
    else:rows.append(dict(prompt=prompt,decoder_prompt=query,answer=answer,user=user,history=list(state['turns']),episode=episode['id'],topic=episode['topic'],turn=i+1,split=split,evidence_scope=False,context_budget=budget))
    state['turns'].append(dict(user=user,assistant=answer))
  result[split]=rows;audit[split]=dict(episodes=len(episodes),rows=len(rows),skipped=skipped)
 keys=[{(r['prompt'],r['decoder_prompt']) for r in result[s]} for s in ('train','dev','held')]
 # Some intentionally identical standalone vocabulary examples are removed from
 # controls rather than counting them as novel language generalization.
 train_keys=keys[0];result['dev']=[r for r in result['dev'] if (r['prompt'],r['decoder_prompt']) not in train_keys]
 known=train_keys|{(r['prompt'],r['decoder_prompt']) for r in result['dev']};result['held']=[r for r in result['held'] if (r['prompt'],r['decoder_prompt']) not in known]
 for split in result:
  unique={}
  for r in result[split]:unique.setdefault((r['prompt'],r['decoder_prompt'],r['answer']),r)
  result[split]=list(unique.values());audit[split]['unique_final_rows']=len(result[split])
 result['audit']=audit
 return result
