# Uczenie odblokowanego H512 z falą — 2026-10-21

## Zakres

Dwie kopie tego samego własnego generatora otrzymały te same poprawki, minibatch po minibatch, oraz identyczne ziarna losowości. W jednej dodawano na wejściu pamięci superpozycję okresów 64 i 4 tokenów, o łącznym RMS 0,15 względem wejścia. W drugiej fali nie było. Ocena odbyła się po wyłączeniu fali.

Odblokowano rzeczywistą warstwę GRU H512: **1 873 920 parametrów**. Łącznie uczono **4 218 917 parametrów**: dekoder, połączenia i H512. Pozostałe zachowane moduły i matryce pozostały zamrożone. Gradienty oraz zmiany wszystkich 8 tensorów H512 sprawdzono, a nie tylko zadeklarowano.

## Przerwa i wznowienie

Po ostrzeżeniu o limicie pierwszą serię zatrzymano po ostatniej zapisanej kontroli kroku 40. Dokładny ostatni krok optymalizatora pierwszej serii nie został zapisany. Przywrócono obie najlepsze kopie z kroku 20 i wykonano kroki 21–80 z nowymi optymalizatorami w obu ramionach. To porównanie po jednakowym restarcie, nie nieprzerwany trening z zachowanym stanem Adam. Odrzucone aktualizacje po pierwszym kroku 20 nie są liczone jako przyjęte uczenie.

## Pełne odpowiedzi

| Model | Pełne odpowiedzi ze źródłem | Wybór źródła | Poprawne cytowanie | Dawny zestaw językowy | Utracone wcześniej poprawne |
|---|---:|---:|---:|---:|---:|
| Przed uczeniem | 0/16 | 8/16 | 5/16 | 5/7 | 0 |
| Odblokowany H512 bez fali | 1/16 | 8/16 | 4/16 | 5/7 | 0 |
| Odblokowany H512 z falą 64 + 4 | 1/16 | 8/16 | 4/16 | 5/7 | 0 |

## Kontrole w trakcie uczenia

| Krok po wznowieniu | Błąd bez fali | Błąd po uczeniu z falą | Zachowane dawne decyzje bez fali / z falą |
|---|---:|---:|---:|
| 40 | 0.771987 | 0.772340 | 64/64 / 64/64 |
| 60 | 0.704096 | 0.703993 | 64/64 / 64/64 |
| 80 | 0.722891 | 0.723696 | 64/64 / 64/64 |

Wybrane kroki: bez fali 60, z falą 60.

Dawne 64 decyzje dotyczą syntetycznego interfejsu faktów. Ten interfejs korzysta z H512 słabiej niż nowy tor pełnego tekstu; sam wynik 64/64 nie dowodzi zachowania wszystkich umiejętności. Osobno pokazano pełne odpowiedzi dawnego małego zestawu językowego.

## Interpretacja
Fala nie zwiększyła liczby pełnych poprawnych odpowiedzi względem kontroli w tej próbie.
Bez fali: 1 pełnych poprawnych odpowiedzi mimo błędnego wyboru źródła przez osobną głowicę. Wskazuje to na niespójność generatora z selektorem w tych przypadkach; samego selektora nie można traktować jako nieomylnego audytora.
Z falą: 1 pełnych poprawnych odpowiedzi mimo błędnego wyboru źródła przez osobną głowicę. Wskazuje to na niespójność generatora z selektorem w tych przypadkach; samego selektora nie można traktować jako nieomylnego audytora.

Zmian względem wcześniejszych eksperymentów z zamrożonym H512 nie można przypisać wyłącznie odblokowaniu pamięci: tutaj zrestartowano również optymalizatory po kroku 20. Wewnętrzne porównanie fala/kontrola pozostaje dopasowane, ponieważ obie kopie miały ten sam restart.

## Ograniczenia

To jeden punkt startowy i jedno ziarno uczenia, mały wcześniej używany zestaw porównawczy 16 zadań źródłowych oraz 7 przykładów wcześniejszych zadań. Nie jest to dowód o całym modelu, całej pamięci ani o wszystkich możliwych falach. Okresy są liczone po tokenach, a nie w hercach fizycznego rezonatora.

Działającego TSI nie podmieniono. Początkowy checkpoint pozostał niezmieniony. Hash pierwotnego artefaktu zachowano jako pochodzenie; aktualny stan pamięci ma osobny hash, aby nie sugerować, że wagi H512 pozostają oryginalne.

Najlepsze wagi to `control.pt` i `wave.pt`. Pary `control-last.pt` / `control-optimizer.pt` oraz `wave-last.pt` / `wave-optimizer.pt` zapisano na ostatnim kroku. Przy dalszym wznawianiu należy użyć zgodnych kroków wag i optymalizatora oraz tego samego harmonogramu; nie łączyć najlepszego starszego checkpointu z nowszym stanem optymalizatora.
