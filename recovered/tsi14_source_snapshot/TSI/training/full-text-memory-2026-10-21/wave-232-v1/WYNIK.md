# Sekwencja impulsów 2–3–2

Test wykonano na kopii eksperymentalnego generatora po treningu równoważącym S1/S2. Siedem impulsów dodano na wejściu pamięci H512 w grupach 2, 3 i 2, z odstępami między grupami. Impulsy zajmują pozycje tokenów wejścia; nie są opóźnieniami zegarowymi ani aktualizacją wag. Amplituda: 0,2 względem RMS wejścia. Pełna definicja i pozycje znajdują się w skrypcie oraz raporcie.

| Pomiar na 8 przykładach rozwojowych | Bez impulsów | Z impulsami |
|---|---:|---:|
| Pełna poprawna odpowiedź | 2/8 | 2/8 |
| Poprawny wybór źródła | 4/8 | 4/8 |

Zmieniło się brzmienie niektórych błędnych definicji, ale nie przybyło poprawnych odpowiedzi. Nawyk wpisywania S1 pozostał. Wagi przed i po są identyczne; wyłączenie impulsów odtworzyło bazową odpowiedź kontrolną. Nie wdrożono impulsów w działającej aplikacji.

## Poprzedzający trening

175 kroków treningu własnego dekodera i połączeń na 3018 przykładach ze zrównoważonymi identyfikatorami zmieniło 71 tensorów, w tym 41 dekodera. Zachowany H512 nie zmienił wag. Błąd rozwojowy spadł z 0,9422 do 0,6751, ale pełne odpowiedzi nie poprawiły się: 2/8 przed i po. Wybór źródła na tych próbkach pogorszył się z 6/8 do 4/8.

Na osobnym zestawie 16 nowych treści pełna poprawność pozostała 0/16, a wybór źródła 8/16. Skład wyników się zmienił: fakty 4→3/8, definicje 4→5/8. To nie jest naprawa błędu i nie uzasadnia podmiany działającego rdzenia.

Dodatkowa próba jednego przebiegu samokorekty z własnym szkicem pogorszyła wynik z 2/4 do 0/4. Nie została wdrożona. Czas oczekiwania sam w sobie nie prowadzi do uczenia.

Wniosek dotyczy wyłącznie tych eksperymentów i małych zestawów. Usunięcie oznaczenia z wejścia, dodatkowy przebieg oraz przetestowana fala nie usunęły wyuczonego skrótu generatora.
