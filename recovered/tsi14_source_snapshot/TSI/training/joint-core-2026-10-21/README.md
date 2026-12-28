# TSI — wspólne uczenie dwóch połówek

Status: lokalny eksperyment, 2026-10-21. Bez podmiany działających paneli.

Oba rdzenie połączono przed wspólnym dekoderem. Gradient przechodzi przez oba generatory i obie pamięci H512. Pierwsza połówka nie jest już zamrożonym doradcą. Osobny wariant kontrolny korzysta wyłącznie z drugiej połówki.

Porównanie: identyczne partie danych, 60 kroków, ten sam początkowy stan i tempo uczenia. Zestaw doboru: 24 zadania. Zadania końcowego sprawdzenia nie służyły do gradientów ani wyboru kroku. Zestaw dawnych zachowań językowych jest powtórkowy i występował w treningu.

| Wariant | Pełne odpowiedzi — dobór | Nowe definicje | Fakty | Dawne definicje | Powtórka językowa |
|---|---:|---:|---:|---:|---:|
| Jedna połówka | 23/24 | 16/16 | 7/8 | 4/8 | 5/7 |
| Dwie połówki | 23/24 | 16/16 | 7/8 | 4/8 | 5/7 |

Wcześniejsze testy — powtórzone bez uczenia i bez zmiany treści. To regresja historyczna, nie nowy ślepy test.

| Zestaw | Jedna połówka | Dwie połówki |
|---|---:|---:|
| original_sources | 12/16 | 12/16 |
| original_dev | 9/14 | 9/14 |
| previous_error_test | 6/8 | 6/8 |
| earlier_dictionary_40 | 16/40 | 17/40 |
| old_language | 5/7 | 5/7 |

Wybrano **dwie połówki do dalszego rozwoju**, zgodnie z decyzją użytkownika. Jest remis w nowych testach i wykryta regresja na wcześniejszych błędach: 6/8 dla obu nowych kandydatów wobec poprzednich 8/8. Wybór kierunku nie oznacza potwierdzonej przewagi ani wdrożenia do paneli.

Wybrany model ma 10,069,132 parametrów; plik wag zajmuje 38.75 MiB. Aktywne rdzenie: 2.

`artifacts/model.pt` to wybrany wariant. Wariant pojedynczy ma fizycznie usunięte wagi nieużywanej pierwszej połówki. `joint.pt` zachowuje eksperyment z dwiema, a `single-with-backup.pt` zachowuje pełny stan kontrolny. Poprzednie archiwum pozostaje bez zmian.

Wyniki dotyczą ograniczonego czytania dwóch krótkich źródeł, definicji i zachowania wcześniejszych odpowiedzi. Nie potwierdzają jeszcze swobodnej rozmowy ani samodzielnej nauki dowolnych tematów. Raporty zawierają również nieudane pełne odpowiedzi.

Ładowanie: `code/load_model.py`, funkcja `load_model()`, następnie `model.answer(tekst)`. Kod korzysta z otaczającego projektu TSI oraz zainstalowanego PyTorch i tokenizera; nie jest osobną paczką portable.
