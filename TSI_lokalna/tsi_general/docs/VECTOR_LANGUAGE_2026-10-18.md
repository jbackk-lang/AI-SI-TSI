# Wektorowe łączenie ról i logika trójstanowa — 18 października 2026

## Działająca funkcja

W tej samej rozmowie wpisz:

```text
Połącz informacje: Zofia daje mapę Irenie. Irena daje mapę Piotrowi.
```

Wynik: **T — potwierdzone dopasowanie ról**, „Zofia → Irena → Piotr”, wraz z dwoma cytatami. Można też podać tekst przez „Przeczytaj:” i potem zapytać „Jak łączą się te informacje?”. W pomocy znajduje się nowy przykład; łącznie jest 27 przykładów.

To pierwszy zakres: zgodność ról w opisach przekazywania przedmiotu, od 2 do 8 rozpoznanych zdań. Nie jest to uniwersalny mechanizm łączenia wszelkiej wiedzy. T dotyczy dopasowania ról i wartości w tekście, nie prawdziwości zdarzeń ani dowodu tożsamości fizycznego przedmiotu. Sam rzeczownik „mapa” w dwóch zdaniach nie dowodzi, że chodzi o ten sam egzemplarz. Wynik nie ustala chronologii ani obecnego właściciela.

## Wektory z zachowaniem ról

Wartości ról są kodowane istniejącym neuronalnym enkoderem wyrazów aktywnego TSI do 96 wymiarów. Cztery role: wykonawca, czynność, obiekt i odbiorca mają oddzielne ortonormalne wektory w macierzy R. V zawiera cztery wektory wartości, a związana reprezentacja ma postać:

**M = Rᵀ V; odzyskanie wartości: V ≈ R M.**

Macierz M ma wymiar 4×96. Ta konstrukcja zachowuje rozdzielenie osoby i przedmiotu, mimo że obie informacje znajdują się w jednej macierzy. Maksymalny błąd numerycznego odzyskania w treningu i ocenach wyniósł około 2,1×10⁻⁷.

Wektor porównania zawiera podobieństwo cosinusowe, logarytm odległości kwadratowej i dwie cechy obecności danych. Wytrenowany komparator MLP ma **259 parametrów** i trzy wyjścia. Uczy się zgodności wartości oraz odróżnienia braku danych od różnicy. Nie uczono tu znaczenia wszystkich wyrazów ani podobieństwa synonimów; różne lemmy pozostają różnymi wartościami. Role nadal wyznaczają matryce i analizator odmiany.

## Logika trójstanowa

Prototypy stanów:

- T = (1,0,0): zgodność potwierdzona w sprawdzanym zakresie.
- F = (0,1,0): rozpoznana niezgodność.
- U = (0,0,1): dane nie wystarczają albo interpretacja jest nierozstrzygnięta.

Komparator zwraca wektor trzech ocen softmax. Nie są one skalibrowanym prawdopodobieństwem prawdziwości informacji o świecie. Niska pewność odczytu jest traktowana jako U.

Istniejący uczony moduł logiki TSI łączy wektory porównania odbiorca–wykonawca, obiekt–obiekt oraz kontekstu operatorem AND. W tej rundzie ponownie sprawdzono 27 kombinacji trzech stanów, bez ponownego uczenia wag logiki. Brak danych nie staje się fałszem: T AND U = U. Rozpoznana niezgodność może rozstrzygnąć połączenie: F AND U = F.

Kontekst pochodzi z jawnych matryc: negacja przekazania wyklucza twierdzenie o dodatnim przekazaniu; możliwość, warunek lub niedopasowane warunki pozostawiają niepewność. Sprzeczne cytaty są zachowywane i oznaczane w analizie, nie uśredniane. Dodatkowe kontrole lemmy, liczby i określeń przedmiotu są oddzielone od ocen sieci. Raport zachowuje surowe odpowiedzi modelu oraz wynik kontroli.

Zatwierdzone dopasowania tworzą macierz sąsiedztwa A. Iloczyn A² pokazuje możliwość złożenia dwóch dopasowań ról między trzema zdaniami. Jest to algebra grafu rozpoznanych relacji, nie dowód przebiegu zdarzeń.

## Trening i pomiar

- 3600 porównań treningowych, 600 deweloperskich i 1200 odłożonych, z rozdzielonym słownictwem.
- 125 kroków, wybór kroku na części deweloperskiej przed odłożoną oceną.
- Odłożone porównania: **1200/1200**, po 400 T, F i U; bez fałszywego T na 800 przykładach F/U.
- Wynik dotyczy porównań zakodowanych wartości ról i masek obecności, nie 1200 dowolnych zadań językowych.
- Natywna logika: **27/27** kombinacji trzech stanów dla potrójnego AND.
- Cała aplikacja: **200/200 testów** na odrębnej pamięci, w tym 16 kontroli nowego przepływu na rzeczywistych zdaniach.
- W przeglądarce: sześć kolejnych poleceń, stan T, różny przedmiot F, możliwość U, złożenie trzech zdań i zachowanie wcześniejszych pełnych odpowiedzi. Enter czyści pole, brak błędów JavaScript i przepełnienia przy szerokości 375 px.

W trakcie przeglądu poprawiono błędne oczekiwanie testowe: „Alicja daje książkę Oskarowi. Marek daje książkę Alicji” dopuszcza strukturalne powiązanie Marek → Alicja → Oskar. Kolejność zapisu nie jest chronologią. Dodano osobny test tego przypadku i test dwóch niezależnych przekazań do tej samej osoby.

Żadne prywatne rozmowy ani notatki nie były materiałem treningowym. Wagi rdzenia H512 i istniejącej logiki nie zostały zmienione w tej rundzie. Wytrenowano i podłączono dodatkowy komparator wektorów, korzystający z aktywnego enkodera. To wdrożony moduł asystenta, odrębny od dawnego odrzuconego prototypu swobodnego generatora.

## Granice i dalsza praca

Nieodczytane zdanie, zaimek wymagający ustalenia osoby, nieznany schemat albo przekroczenie ośmiu zdań wymagają doprecyzowania. Synonimy rzeczowników i tożsamość egzemplarzy przedmiotów nie są rozwiązywane automatycznie. Następne rozszerzenie powinno dotyczyć jawnego powiązania zaimków, identyfikatorów przedmiotów oraz kolejności i warunków zdarzeń, z osobnymi testami błędnych połączeń.

Aktywny komparator: `artifacts/vector_language`. Dane, skrypty i pełne wyniki: `training/vector-language-2026-10-18`. Kopia plików do cofnięcia: `backups/before-vector-language-2026-10-18`. Pamięć użytkownika pozostaje niezależna. Publicznie udostępniamy tylko opis i demonstracyjny zrzut ekranu.

![Dopasowanie ról T w panelu — dane demonstracyjne](dashboard-vector-language.png)
