# Uczone składanie pełnych odpowiedzi — 18 października 2026

## Wdrożony wynik

Włączono do rozmowy wytrenowany moduł TSI układający pełne zdania z rozpoznanych fragmentów źródła. To działająca część lokalnego asystenta, odrębna od wcześniejszego odrzuconego prototypu generatora opowiadań. W tej rundzie nie zmieniano wag H512 po poprzednim treningu.

Przykład rzeczywistej odpowiedzi:

- Źródło: „Zieloną książkę Oskarowi przekazuje Alicja.”
- Pytanie: „Komu Alicja przekazuje zieloną książkę?”
- Odpowiedź: „Oskar. Alicja przekazuje zieloną książkę Oskarowi.”, następnie oryginalny cytat.

Wykryta zmiana osoby, koloru lub przeczenia w propozycji odpowiedzi pozostaje odrzucana. Gdy całe zdanie źródłowe jest rozpoznane, kontrola znaczenia może dodatkowo zaproponować pełną wersję zgodną ze źródłem. Nie nadpisuje przy tym tekstu użytkownika.

## Co rzeczywiście jest uczone

Moduł ma **8736 parametrów**: kodowanie cech ról, stan rekurencyjny GRUCell i uczony wybór kolejnego fragmentu przez uwagę. Uczy się kolejności fragmentów i zakończenia zdania. Podczas generowania nie korzysta z gotowej tablicy kolejności ról ani zapisanych odpowiedzi. Treść fragmentów pochodzi z tekstu użytkownika; model nie dopisuje słów spoza źródła. To ograniczone generowanie przez układanie fragmentów, nie swobodny model wiedzy lub opowiadań.

Odmianę i role nadal ustalają Morfeusz oraz jawne matryce. Uczony moduł otrzymuje już oznaczone role — wynik jego treningu nie jest wynikiem samodzielnego odczytu surowego tekstu. Zachowuje istniejące formy fleksyjne, zamiast tworzyć nowe odmiany od zera. To rozdzielenie pozwala osobno kontrolować rozumienie i zapis odpowiedzi.

Przy wyszukiwaniu kolejnego fragmentu model wyklucza powtórne użycie tego samego fragmentu. Próba zakończenia z pominięciem części tekstu jest odrzucana. Dostępne są trzy alternatywne plany; każdy pełny kandydat przechodzi kontrolę zgodności ze źródłem. Brak zatwierdzonego zdania zachowuje dotychczasową odpowiedź z cytatem.

## Trening i pomiar

- 480 autorskich przykładów treningowych, 120 deweloperskich i 240 odłożonych.
- W odłożonej części użyto innych imion, rzeczowników, przymiotników i czasowników; struktury ról pozostają znanego typu.
- 100 kroków treningu; krok 25 wybrano według części deweloperskiej, bez wyboru na końcowym zestawie.
- Odłożone składanie zdań: **240/240 dokładnie zgodnych z oczekiwanym zdaniem**; wszystkie kandydaty przeszły kontrolę znaczenia. Wszystkie odpowiadające pytania były obsługiwane przez istniejący kontroler znaczenia.
- Początkowy, losowy planista: 0/120 na części deweloperskiej; po treningu 120/120.
- Podczas tworzenia treningu 34 niejednoznaczne lub nieobsługiwane propozycje źródeł odłożono osobno; nie są zaliczonymi przykładami. Zestawy deweloperski i końcowy nie wymagały odrzuceń w przyjętym generatorze.
- Pełna regresja aplikacji: **184/184 testów**, 201,18 s, na odrębnej pamięci. Obejmuje dawne funkcje i 17 kontroli pełnych zdań, kontrprzykładów, niejednoznaczności, uszkodzenia wag i kontroli alternatywnych planów.
- Przeglądarka: sześć kolejnych poleceń, pełna odpowiedź, odrzucenie zamienionych ról, poprawka zmienionego koloru, zachowanie przeczenia, Enter i widok 375 px. Bez błędów JavaScript i poziomego przepełnienia.

W testach wychwycono wielką literę pozostającą na przenoszonym przymiotniku; poprawiono jej obsługę na podstawie wybranej analizy gramatycznej. Nazwy własne pozostają zachowane. Konstrukcja „Książki Markowi nie daje Anna” może pozostać niejednoznaczna z powodu analiz nazwy własnej i rzeczownika; nie wymusza się wtedy jednego odczytu.

## Zakres i granice

Obsługiwane jest pojedyncze, w pełni rozpoznane zdanie źródłowe, także z przeczeniem, grupą czasownika modalnego, czasem i miejscem. Odpowiedź może powstać z kilku osobno dopasowanych cytatów, ale moduł nie rozwiązuje jeszcze zaimków między zdaniami ani wielozdaniowych zależności przyczynowych. Warunek, konflikt, nieodczytany fragment lub nieznana konstrukcja nie stają się bezwarunkowym twierdzeniem. Kontrola zgodności ze źródłem nie jest dowodem prawdziwości źródła.

Wynik 240/240 dotyczy kontrolowanego zestawu z podanymi rolami, a nie dowolnej rozmowy po polsku. Swobodne opowiadania i szerokie wyjaśnienia pozostają do rozwinięcia. Prywatnych rozmów ani pamięci użytkownika nie użyto do treningu.

## Ślady i cofnięcie

Dane, wagi, skrypt i pełne odpowiedzi: `training/sentence-language-2026-10-18`. Aktywny model: `artifacts/sentence/active.json`. Kopia wcześniejszych plików i manifest: `backups/before-sentence-training-2026-10-18`. Wycofanie polega na przywróceniu plików z kopii i ponownym uruchomieniu aplikacji; trwałe notatki pozostają niezależne.

![Przykładowa odpowiedź w panelu, wyłącznie dane demonstracyjne](dashboard-language.png)
