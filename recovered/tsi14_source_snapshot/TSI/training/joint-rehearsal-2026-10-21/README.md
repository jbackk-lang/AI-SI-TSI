# TSI — powtórki i wycofywanie podpowiedzi

Stan: 2026-10-21. Dwie aktywne połówki, wspólny dekoder. Trening odczytu odpowiedzi; obie wcześniej wytrenowane sieci i pamięci H512 zachowane bez zmiany wag. Osobne matryce uwagi, pozycji i bramki chronią wcześniejszy odczyt definicji przed kolizją z odczytem faktów. Podział wynika z istniejących ról terminu i objaśnienia, nie z listy konkretnych słów.

Wykonano 400 kroków. Każda partia: trzy zadania dotyczące faktów i jedna definicja jako powtórka. Podpowiedź trafiała tylko do drugiej połówki: co drugi krok na początku, później co czwarty, a w ostatnich 200 krokach była wyłączona. Osobne imiona, przedmioty i zadania służyły do końcowego sprawdzenia. Testów nie użyto do gradientów ani doboru kroku.

**Wszystkie wyniki poniżej uzyskano bez podpowiedzi.** Liczymy pełne odpowiedzi zgodne z oczekiwanym tekstem, nie tylko właściwy numer źródła.

| Zestaw | Przed | Po |
|---|---:|---:|
| old_errors | 6/8 | 8/8 |
| original_sources | 12/16 | 12/16 |
| original_dev | 9/14 | 9/14 |
| dictionary_40 | 17/40 | 19/40 |
| old_language | 5/7 | 5/7 |
| new_definitions | 16/16 | 16/16 |
| fresh_facts | 23/24 | 24/24 |

Wcześniejsze zadania łącznie: **49/85 → 53/85**.
Czy zachowano każdą wcześniej poprawną odpowiedź w tych zestawach: **tak**. Szczegóły naprawionych i utraconych przypadków zawiera comparison.json.
Wybrany krok: 400. Obie sieci bazowe zachowane; nauczyły się macierze uwagi, pozycji i bramki kopiowania faktów. Poprzednie macierze odczytu definicji są zachowane wewnątrz tego samego pliku modelu.

Plik modelu: 39.05 MiB, 10,147,343 parametrów. model.pt to kandydat po powtórkach, rollback.pt to wcześniejszy model dwupołówkowy. last-optimizer.pt zawiera stan ostatniego kroku treningu wspólnego odczytu, przed dołączeniem chronionych macierzy definicji; nie jest samodzielnym punktem wznowienia chronionej wersji.

To ograniczony test czytania krótkich źródeł i składania odpowiedzi. Nie dowodzi jeszcze swobodnej rozmowy ani samodzielnego uczenia dowolnej wiedzy. Starsze zestawy są testami regresji historycznej, a nie nowymi ślepymi testami.

Model można wczytać przez code/load_model.py w otaczającym projekcie TSI. Działające panele nie zostały podmienione.
