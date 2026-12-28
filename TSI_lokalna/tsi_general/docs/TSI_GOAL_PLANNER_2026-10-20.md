# TSI — polecenie, matryce wejścia/wyjścia i plan

Stan: 20 października 2026. Wersja wspólnego modułu: 0.4.0.

## Co działa

Polecenie z jawnymi danymi → matryca pojęć i ról → projekcja relacji odczytywana przez transformer TSI → matryca celów, wymaganych danych i zależności → plan → wykonanie z kontrolą każdego kroku.

Słownik matrycowy zawiera 1596 form i 18 kolumn pojęć. Odmiany wygenerowano istniejącym modułem Morfeusz/SGJP; nie zapisuje się całych zdań jako komend. Form biernych typu „podanej” nie traktuje się jak polecenia „podaj”. Transformera relacji nie przedstawiamy jako modelu samodzielnie odczytującego surowy tekst: rolę słów i zakres wprowadza warstwa gramatyczna.

Obsługiwane cele: pochodna, funkcja pierwotna, całka oznaczona, równanie rzeczywiste, wyznacznik i odwrotność macierzy, sprawdzenie odwrotności mnożeniem, analiza próbek oraz projekt budżetu z kontekstu danych. Plan korzysta z deklarowanych wymagań i rezultatów narzędzi; brakujące dane są wskazywane po nazwie, np. górna granica całki. Można wskazać kilka niezależnych celów.

## Przykłady

- `Wyznacz pochodną i całkę: x^2` — dwa cele, dwa sprawdzane kroki.
- `Odwróć macierz i sprawdź mnożeniem: [[2,1],[1,1]]` — obliczenie i kontrola tożsamości.
- `Nie obliczaj pochodnej, lecz wyznacz całkę: 2*x` — celem jest tylko całka.
- `Z podanej pochodnej wyznacz pierwotną: 6*x^2` — pochodna jest źródłem, nie drugim celem.
- `Oblicz całkę oznaczoną: x^2; od 0` — pytanie o górną granicę.

Dla sygnałów można przekazać tablicę po dwukropku albo `task_context.values`. Dla budżetu aplikacja przekazuje `task_context` z `context.records`, datą `today` i profilem `profile`. Kwoty rekordów zapisuje się w całkowitych groszach. Bez danych transakcji TSI ich nie wymyśla.

## Wyniki i zakres

Kontrola regresji pełnego przepływu: **32/32**, w tym **24/24 matematyczne**. Żadne z **16** poleceń negatywnych i nieobsługiwanych nie otrzymało planu do wykonania. Testy modułu i planera: **51/51**. To przypadki kontrolne obsługiwanego zakresu; nie niezależny sprawdzian dowolnego języka ani pełnej pracy wykładowcy, zarządcy czy analityka.

Osobny trening klasyfikatora tekstowego zakończył się **23/32**, z jednym błędnym zaakceptowaniem; **nie został wdrożony**. W aktywnym przepływie użyto matrycy pojęć/gramatyki i wcześniej zakwalifikowanego transformera relacji `TSI-SHARED-EVIDENCE-bc8e21c9` z kontrolą dokładną. Dotychczasowy H512 pozostaje aktywny.

Dowolne sekwencje typu „potem zrób to z poprzednim wynikiem”, nieznane działania, złożone warunki i swobodny wykład nie są objęte tym zakresem. Niepewnego powiązania danych nie zastępuje się zgadywaniem. Zewnętrznego AI nie podłączono. Paczki ZIP nie zmieniano.


## Domknięcie błędów przed konsolidacją wag

Naprawiono zapisywanie planu i śladu wykonania do historii, dzięki czemu ponowny audyt odpowiedzi ma dostęp do kontroli kroków. Rozpoznane zanegowane i warunkowe cele nie przechodzą do starszego wykonawcy. Treść budżetu po dwukropku jest odczytywana jako jawny JSON albo wymaga doprecyzowania. Mnożenie macierzy nie oznacza automatycznie obliczania odwrotności; niejednoznaczna kompozycja operatorów wymaga wskazania relacji.

Weryfikacja po naprawach: 51/51 testów modułu, 32/32 regresji (24/24 akademickie), 0/16 niedozwolonych planów, 7/7 kontroli HTTP wraz z ponownym audytem i 4/4 dodatkowych kontroli HTTP negacji/niejednoznaczności. Wagi rdzenia nie zostały zmienione. Następny etap: odrębny trening reprezentacji wejścia/wyjścia, wspólne dostrajanie z zachowaniem starych umiejętności, kwalifikacja przed aktywacją.
