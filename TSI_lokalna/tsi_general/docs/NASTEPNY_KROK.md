# Punkt kontynuacji — 2026-10-18

Wdrożony moduł: TSI-CONTEXT-TRANSFORMER-P266391-f46d61cf. Rdzeń H512 nadal aktywny. Brak aktywnego treningu w tle.

Wyniki: 640/640 odłożonych macierzy, 512/512 losowego stresu, 972/972 dodatkowych prób (720 to permutacje sześciu tych samych faktów); moduł 33/33, zmieniona rozmowa 65/65. Pełny poprzedni stan 237/238; pojedyncze powtórzenie 1/1. Nie ustalono jednoznacznie przyczyny pierwszego niepowodzenia.

Następny krok: rozszerzyć adapter o zdania złożone z pełnymi członami „Anna ma mapę, ale Marek nie ma samochodu”. Najpierw testy przeciwne, negacje, brak podmiotu i przypadki niejednoznaczne. „Lub” nie może zamieniać obu możliwości w dwa fakty; „jeśli” nie może potwierdzać przesłanki. Zachować cytaty oraz zakresy fragmentów. Sprawdzić zachowanie starych odpowiedzi i ról przed wdrożeniem.

Następnie: odwołania zaimkowe z kontrolą niejednoznaczności oraz osobny adapter EN do wspólnej macierzy. Nie obiecywać swobodnego generowania. Uczenie nadal uruchamiane świadomie, bez prywatnych notatek jako materiału.

Przy potwierdzonym zapominaniu: zwiększać pojemność właściwego modułu, trenować z powtórkami i zachować poprzednie wagi. Wariant 512/6 istnieje jako możliwość konfiguracji, nie jest wytrenowany. Raporty i odtwarzalne skrypty są w training/context-transformer-2026-10-18.


## Przygotowany materiał zdań złożonych

384 syntetyczne pytania w 8 grupach: koniunkcja, koniunkcja z negacją, kontrast w obu kolejnościach, alternatywa, warunek, warunek z potwierdzoną przesłanką i sprzeczność. Dwa pytania do każdego źródła. Podział: 240 trening / 48 walidacja / 96 test; całe scenariusze pozostają w jednym zbiorze, bez wspólnych tekstów źródłowych.

Materiał: `training/compound-curriculum-next`. Status: przygotowany, jeszcze niewykorzystany do treningu. Przed treningiem sprawdzić niezależnie etykiety nauczyciela. Nie zamieniać alternatywy w dwa fakty ani warunku w zaobserwowane zdarzenie. Obecne wagi i działająca aplikacja pozostają bez zmian.


Kontrola etykiet materiału: **384/384** zgodne z niezależnym przeglądem wszystkich czterech wartościowań dwóch zmiennych logicznych. Źródło sprzeczne daje U, bez wyprowadzania dowolnych faktów. Kontrola dotyczy ośmiu zadeklarowanych konstrukcji, nie dowolnego odczytu języka. Raport: `training/compound-curriculum-next/label-audit.json`. Trening tego materiału nie został uruchomiony.


## Dodatkowy komponent KHIPU

Gotowy lokalny moduł PyTorch: `modules/tsi_khipu.py`, 16/16 testów, porównanie pięciu ziaren. Preferować dalsze próby ciągłego bottlenecku. Obecny porównywacz ról pozostał aktywny: nowe warianty dały ten sam wynik 1200/1200 przy większej liczbie parametrów. Nie podmieniać liczb, masek braków ani audytu przyczynowości kwantyzacją. Szczegóły: `docs/KHIPU_PORT_2026-10-18.md`.


## Zrealizowane: odczyt zdań złożonych

Czytnik wdrożony, 384/384 materiału, 264/264 regresji. Trening wag nie był potrzebny do obsługi nowych macierzy. Następny etap: ostrożne odwołania zaimkowe i brakujący podmiot, z niejednoznacznością kończącą się U lub doprecyzowaniem. Dokumentacja: `docs/COMPOUND_CONTEXT_2026-10-18.md`.


## Zrealizowane: podstawowy EN i odpowiedzi

Czytnik oraz odpowiedzi PL/EN wdrożone. Wspólna macierz, 29 angielskich haseł, pełna regresja 290/290, końcowe testy EN 28/28. Następne zadania: zaimki, określone odniesienia (`the`) i szerszy słownik. Nie przedstawiać tego jako swobodnego angielskiego generatora. Szczegóły: `docs/ENGLISH_CONTEXT_2026-10-18.md`.
