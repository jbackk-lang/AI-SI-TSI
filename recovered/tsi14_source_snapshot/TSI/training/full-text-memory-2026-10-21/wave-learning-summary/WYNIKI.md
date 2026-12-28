# Fale podczas uczenia generatora TSI — 2026-10-21

Celem było sprawdzenie, czy pobudzenie wejścia pamięci pomaga utrwalić korekty w wagach, a nie tylko chwilowo zmienia odpowiedź.

## Porównanie uczenia

Każda z czterech kopii wystartowała z tych samych wag, otrzymała te same 80 partii poprawek i te same ziarna losowości. Optymalizator, funkcja błędu i zasada wyboru najlepszego kroku były wspólne. Wskazane poniżej wyniki zmierzono **po wyłączeniu fal**.

| Wariant | Najniższy błąd rozwojowy | Pełne odpowiedzi | Poprawny wybór źródła | Poprawne cytowanie |
|---|---:|---:|---:|---:|
| Zwykły trening | 0.714401 | 0/16 | 8/16 | 3/16 |
| Fala 232 | 0.715760 | 0/16 | 8/16 | 3/16 |
| Fala okresu 64 | 0.714435 | 0/16 | 8/16 | 3/16 |
| Nałożenie 64 + 4 | 0.714436 | 0/16 | 8/16 | 3/16 |

Przed tym treningiem: 0/16 pełnych odpowiedzi, 8/16 wyborów źródła i 5/16 cytowań.

Pełna odpowiedź wymagała zgodnej treści i prawidłowego oznaczenia źródła. Mniejsza liczba błędnych napisów S1 nie wystarcza: generator potrafił zastąpić je S2 albo pomylić osobę z informacją z innego źródła. Raporty zawierają wszystkie odpowiedzi do kontroli.

H512 przepuszczał sygnał i gradient do wejściowych połączeń, ale jego zachowane wagi były zamrożone. Uczono cały własny dekoder i uczone połączenia. Nie jest to dowód dotyczący treningu samego odblokowanego H512 ani całego działającego TSI.

## Co rzeczywiście sprawdzono

- Sekwencje 232, 23233, 323, 223, 332, 222, 333 i 12321 w obu kierunkach impulsu, ze zrównaną energią pobudzenia.
- Najniższy błąd liczbowy dla 12321 nie poprawił pełnych odpowiedzi: nadal 2/8.
- Dla wskazanego 23233 pełne odpowiedzi: 2/8; poprawny wybór źródła: 4/8.
- Przegląd okresów 2–64 tokenów i faz. Wybrany do treningu okres 64 miał największą zmierzoną reakcję odczytu pamięci w tym zakresie.
- Rozszerzenie przeglądu do 128, 256 i 512 tokenów oraz niemal stałego pobudzenia. Reakcja rosła w stronę stałego bodźca; nie znaleziono wyraźnego piku świadczącego o rezonansie.
- Superpozycja wolnego okresu 64 i szybkiego okresu 4. Łączne pobudzenie miało ten sam względny RMS 0,15 jak pojedyncza fala. Test sprawdził normalizację, nienaruszone dopełnienie, niezależność od przyszłych tokenów i identyczność po wyłączeniu.

## Ograniczenia i stan wdrożenia

To mały eksperyment z jednym ziarnem losowości, na wcześniej wykorzystywanym zestawie porównawczym 16 przykładów. Nie potwierdza uniwersalnej skuteczności ani niemożliwości wykorzystania innych fal. Obecne próby nie uzasadniają traktowania pobudzenia jako potwierdzonego rezonansu wspomagającego naukę.

Nie podmieniono modelu działającej aplikacji, nie zmieniono jego notatek i nie przebudowano portable. Początkowy checkpoint pozostał niezmieniony. Wszystkie kandydaty i odpowiedzi pozostają lokalnie.

## Zamiana kolejności

Zamiana jednoczesnego dodawania wolna + szybka na szybka + wolna dała bitowo identyczny sygnał w trzech sprawdzeniach: maksymalna różnica 0. Nie testowano tu osobnych kolejnych etapów treningu z odwróconą kolejnością fal.

Stosunek okresów 64:4 wynosi 16:1, czyli w jednym wolnym cyklu mieszczą się 16 szybkie. Stosunek harmoniczny nie jest sam w sobie dowodem rezonansu ani skuteczniejszego uczenia. [Opis rezonansu i harmonicznych w OpenStax](https://openstax.org/books/university-physics-volume-1/pages/16-6-standing-waves-and-resonance).

## Wniosek z tej próby

Nie znaleziono przewagi testowanych fal nad zwykłym treningiem generatora. Błąd przypisywania źródła nie został usunięty. Pełna poprawność pozostała 0/16; poprawne cytowania pogorszyły się z 5/16 przed treningiem do 3/16 we wszystkich czterech wariantach. Żaden z kandydatów nie został wdrożony.
