# TSI — uczniowie solvera i logiki

Stan: 21 października 2026. Lokalny pakiet badawczy, bez podmiany paneli. Zwykły odczyt źródeł zachowuje sprawdzone wcześniej wagi; ponowiono kontrolę 8/8. Poprzedni zaakceptowany model źródeł jest w rollback-source.pt.

## Nauczyciel matematyki

SymPy przygotował 768 przykładów treningowych, 48 do doboru wag i 72 do testu. Pierwsze 800 kroków odczytu matematycznego dało 2/72. Następnie uczono wejściowe reprezentacje matematyczne oraz role liczb i działań na obu połówkach przez 1000 kroków. Nauczyciel nie jest wywoływany przez answer_math.

| Rodzaj | Ponowiony zestaw | Świeży zestaw |
|---|---:|---:|
| arithmetic | 1/24 | 2/16 |
| fractions | 3/24 | 2/16 |
| equations | 3/24 | 1/16 |

To za mało do niezawodnego liczenia. Zestawy obejmują zakresy znane z treningu; świeży zestaw wyklucza również wcześniej widziane odwrócenia przemiennych działań. Nie jest to sprawdzian ekstrapolacji na dowolne liczby.

## Nauczyciel logiki

Bezpośredni uczony odczyt całej wypowiedzi uzyskał 36/39 na powtarzanych prostych przypadkach i 30/48 na nowych złożeniach. Jeden wariant roli wejściowej błędnie wybierał końcowe „Wynik: T/F/U”; oznaczono go jako niewiarygodny test wejścia i poprawiono wyznaczanie zakresu.

W dołączonym wariancie formalnym parser rozkłada składnię, a sieć o 483 parametrach oblicza wynik operatora z wektora operator/lewy stan/prawy stan. Nauczyciel podał wszystkie 39 kombinacji AND, OR, NOT, IMPLIES i EQUIV dla T/F/U. Sieć nie zawiera ręcznej tablicy zwracanych wyników; parser nie oblicza prawdy.

| Sprawdzian formalnego wykonania | Wynik |
|---|---:|
| Nauczone kombinacje operatorów | 39/39 |
| Wcześniejsze złożenia | 48/48 |
| Nowe zagnieżdżone wyrażenia | 100/100 |

Wszystkie elementarne stany operatorów należały do treningu; nowe są ich złożenia. To nie dowodzi rozumowania na dowolnym opisie słownym ani naprawy swobodnego generatora. Kontrola składni odrzuca m.in. brak argumentu lub nawiasu.

## Użycie w istniejącym projekcie TSI

`code/load_model.py` udostępnia load_model(). Zapisany model ma trzy odrębne wejścia:

- `answer(tekst)` — wcześniejszy wspólny odczyt źródeł;
- `answer_math(tekst)` — eksperymentalny uczeń matematyki, bez solvera podczas odpowiedzi;
- `answer_logic(wyrażenie)` — formalne wyrażenie T/F/U rozłożone na kroki, z uczonymi operatorami i śladem.

Cały plik modelu: 11,239,938 parametrów, 43.24 MiB. Zapis obejmuje też pomocnicze głowice użyte do uczenia ról. Python i zależności nie są częścią pakietu.

## Próba nieprzyjęta

Osobny trening 600 kroków poprawił rozpoznanie braku informacji z 9/13 do 13/13, ale pogorszył fakty z 37/40 do 31/40 i definicje z 7/30 do 4/30. Łącznie spadł z 53/85 do 48/85. Tych wag nie włączono do niniejszego modelu; raport zachowano w wynikach.
