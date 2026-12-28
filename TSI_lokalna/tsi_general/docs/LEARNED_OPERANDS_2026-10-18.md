# Uczony odczyt operacji i argumentów — 18 października 2026

Włączono model `TSI-OPERANDS-P99015-a10e8d8f`: dwukierunkowy GRU, klasyfikacja czterech operacji i wskazanie dwóch argumentów. Ma 99015 parametrów. Wagi tego modułu były rzeczywiście trenowane. Główne wagi H512 i solvery pozostają bez zmian.

Moduł nie dopasowuje pełnego polecenia do listy regexów. Liczebniki są normalizowane, a sieć wybiera operację i kolejność wskazanych w tekście liczb. Następnie istniejący kalkulator sprawdza rachunek. Niepewna, nieobsługiwana lub niebezpiecznie niepełna propozycja nie jest wykonywana przez ten moduł. Model jest dodatkowym czytnikiem; dotychczasowe narzędzia zachowują zadania wieloetapowe i przypadki poza jego zakresem.

Trening: 672 przykładów z 56 rodzin sformułowań. Liczby były maskowane, aby uczyć odczytu, a nie zapamiętywać wyniki. Dobór checkpointu oparto na osobnym zbiorze rozwojowym: 32/32. Ocenę końcową wykonano na 128 zadaniach z całych odłożonych rodzin zdań: poprzednia ścieżka poprawna na 24; nowy model zaakceptował 80, z czego poprawnych 80. Odrzucone zadania nie są liczone jako poprawne odpowiedzi modelu. Pozostało 0 błędnie zaakceptowanych w tej ocenie.

Zachowano odpowiedzi na 22 wcześniejszych zadaniach w całym przepływie (z dotychczasową ścieżką dla przypadków nieprzejętych przez model). Sprawdzono odmowy dla dodatkowych warunków, jednostek, alternatywy i negacji. Test integracyjny wyłącza stary parser pełnych poleceń i potwierdza, że „Dodaj 3 minus 7” nadal otrzymuje −4 przez uczony moduł.

Zakres: cztery działania na dwóch liczbach, wybrane polskie i angielskie sformułowania, wysoka wymagana pewność i znane słownictwo. Wynik na syntetycznych odłożonych rodzinach nie dowodzi uniwersalnego rozumienia języka. Danych końcowego sprawdzianu nie używano w gradientach. Trening nie działa automatycznie podczas rozmowy.

Ta aktualizacja dotyczy ogólnej TSI w AI-SI. Wydana wcześniej paczka portable math validatora pozostaje osobnym, zweryfikowanym stanem i nie zawiera tego nowszego modułu.
