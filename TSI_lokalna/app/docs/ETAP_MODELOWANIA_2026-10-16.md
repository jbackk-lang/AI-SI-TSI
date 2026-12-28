# Od opisu do modelu — etap kontrolowany

Stan: 16.10.2026.

## Punkt wyjścia

Rzeczywiste wywołanie wcześniejszego panelu z opisem „Suma dwóch liczb wynosi 30. Pierwsza jest o 10 większa od drugiej.” i pustym wyrażeniem zwróciło „Potrzebne dane”. Menedżer nie utworzył modelu z tego opisu. To pojedyncza próba zakresu, nie ocena statystyczna.

## Nowa funkcja

Kontrolowana gramatyka rozpoznaje pełny opis jednego z czterech typów. Definiuje niewiadome, zapisuje zależności i dziedzinę, rozwiązuje model w SymPy, podstawia wynik do wszystkich relacji oraz przekazuje równanie po eliminacji do istniejącego adaptera math-validatora. Porównuje oba wyniki. Nie przekazuje dowolnego tekstu do eval ani do sympify; liczby są wydobywane wyłącznie z ograniczonych wzorców.

| Rodzina | Przykład modelu |
|---|---|
| Suma i różnica | x+y=30, x−y=10 |
| Suma i proporcja | x+y=30, x=2y |
| Obwód prostokąta i różnica boków | 2(x+y)=30, x−y=3; x>0, y>0 |
| Zakup z kosztem stałym | 3x+5=20; x≥0 |

Przykłady opisów znajdują się w panelu. Obsługa dotyczy tych wzorców; sama parafraza może być poza zakresem.

## Sprawdzenie

Zaliczone **81 testów**: 5 przykładów (w tym liczby dziesiętne), 12 odmów i kontroli granicznych, 60 wariantów parametrów z ustalonym ziarnem 470213, 4 rzeczywiste wywołania lokalnego walidatora. Sprawdzono zgodność rozwiązań z oczekiwanymi wartościami, reszty wszystkich równań, dziedziny oraz zachowanie przy brakujących, dodatkowych i sprzecznych warunkach.

To testy implementacji, przygotowane wraz z parserem; nie są niezależnym testem reprezentatywnej populacji zadań. Podstawienie nie potwierdza ogólnej poprawności rozumienia opisu. Parser nie ma automatycznie ignorować dodatkowej treści, zgadywać jednostek ani dopowiadać warunków.

Wyrażenie „dwa razy większa” jest odsyłane do doprecyzowania. Niepełny opis i zmieszane jednostki również wymagają wyjaśnienia. Ujemna długość lub cena daje sprzeczność z dziedziną.

## Dostęp

Panel: `/zadania-tekstowe` w lokalnym TSI na porcie 8795. Osobne wejście programu: `run_text_problem.py` z argumentem `--text` oraz opcjonalnym `--output-directory`. Wynik i dziennik wykonania są lokalne.

## Granice i kolejny etap

Nie wykonano treningu modeli, nie zmieniono checkpointu aktywnego menedżera ani rdzenia. To deterministyczny etap formulacji i walidacji. Kolejny etap powinien porównać reprezentacje uczone na parach opis–model, z osobnym zbiorem parafraz, kontrolą dodatkowych warunków, jednostek i odmowy. Dopiero takie badanie może potwierdzić szerszą zdolność językową TSI.


## Kontrola wdrożenia

Cztery rodziny przeszły próbę przez przeglądarkę; niejednoznaczność wymaga doprecyzowania. Sprawdzono szerokości 1366 i 390 pikseli bez błędów JavaScript. Wcześniejszy menedżer nadal rozwiązał x**2−9 z wynikami −3 i 3. Sprawdzono sumy SHA-256 11 chronionych plików oraz aktywnego checkpointu. Nie powtarzano wcześniejszych zestawów 80 i 240 przypadków. Raport maszynowy: TEXT_MODEL_VERIFICATION.json.
