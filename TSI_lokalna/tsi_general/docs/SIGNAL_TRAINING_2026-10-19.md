# Dalszy trening sygnałów — 19 października 2026

Rozwijany jest oddzielny uczony moduł TSI do pięciu składników szeregu: trend, skok, impuls, okresowość i pojedynczy zwrot. Moduł nie zastępuje symbolicznego obliczania całek. Wagi głównego rdzenia rozmowy nie są zmieniane w tej partii.

V4, TSI-SIGNALS-MULTI-7bf4afee: 10500 przykładów treningowych, 17348 parametrów, 68 cech. Odłożony test 1700: micro-F1 98,28%, pełny zestaw etykiet 1595/1700; 1 fałszywy składnik na 200 stabilnych. Osobny stress 93/100. Nowe krzywe stałe, gładkie monotoniczne i sinusy: 100/100 w każdej rodzinie. Dodatkowo 56 kontroli cech/wejścia oraz 17 kontroli modułu PL/EN. Wszystkie 16 kombinacji rozpoznane także po odwróceniu znaku. Nadal błędne opisy paraboli obejmującej minimum i wartości bezwzględnej; brak podstaw do automatycznej analizy dowolnej całki.

V3, osobny rozkład liniowych trendów i zaszumionych mieszanin: micro-F1 98,61%, pełny zestaw 95,12%, stress 96/100. Wyniki V3/V4 są z różnych zestawów; nie stanowią kontrolowanego rankingu modeli. V4 dodaje zakres gładkich monotonicznych krzywych i stałych.

V2: 7000 przykładów treningowych, 1700 odłożonych testowych. Micro-F1 95,83%, dokładny zestaw 86,71%, ale trudny stress tylko 78/100; model nie spełnił ustalonego progu. Zachowano wynik negatywny. Test przeniesienia na krzywe ujawnił błędne skoki w stałych i gładkich funkcjach.

Kolejne próby opisują protokoły V3/V4, a dokładne zakończone wyniki zawiera CHECKPOINT.json i raporty przy modelach. V4 rozszerza dane o gładkie monotoniczne przebiegi i dokładne stałe. Testy końcowe są rozłączne od treningu i doboru progów.

V9 aktywowano jako jawnie wybierany tryb sygnałów w panelu po kwalifikacji i kontroli integracji. Krzywe nieliniowe spoza zakresu, osobliwości i zbieżność wymagają oddzielnej oceny i solvera. Weryfikacja istniejącego solvera: całka x^2 od 0 do 3 =9, sin(x) od 0 do 6 =1-cos(6), 1/x przez zero zatrzymana na kontroli dziedziny.

## Kolejny trening: kierunek bazowego przebiegu

Model TSI-SIGNALS-TURNING-82843563, 20101 parametrów, dodatkowa etykieta minimum/maksimum bazowej składowej. Test 2000 nowych okien: micro-F1 95.45%, pełny zestaw 1731/2000. Gate kwalifikacji: False. Wdrożenie w panelu: nie.

Krzywe: constant: 100/100, monotonic: 100/100, periodic: 100/100, quadratic_turn: 100/100, absolute_turn: 100/100, quartic_turn: 100/100, unseen_smooth_absolute: 100/100.
Pełne wyniki zachowania wcześniejszych umiejętności, stresu i progów w CHECKPOINT.json i raporcie przy modelu. Etykieta zwrotu nie zastępuje obliczenia pochodnej i kontroli dziedziny.

## Kolejny trening: kierunek bazowego przebiegu

Model TSI-SIGNALS-TURNING-6e5aec45, 37637 parametrów, dodatkowa etykieta minimum/maksimum bazowej składowej. Test 2000 nowych okien: micro-F1 97.33%, pełny zestaw 1830/2000. Gate kwalifikacji: False. Wdrożenie w panelu: nie.

Krzywe: constant: 100/100, monotonic: 100/100, periodic: 100/100, quadratic_turn: 92/100, absolute_turn: 100/100, quartic_turn: 100/100, unseen_smooth_absolute: 92/100.
Pełne wyniki zachowania wcześniejszych umiejętności, stresu i progów w CHECKPOINT.json i raporcie przy modelu. Etykieta zwrotu nie zastępuje obliczenia pochodnej i kontroli dziedziny.

## Kolejny trening: kierunek bazowego przebiegu

Model TSI-SIGNALS-TURNING-4f406664, 39173 parametrów, dodatkowa etykieta minimum/maksimum bazowej składowej. Test 2000 nowych okien: micro-F1 97.13%, pełny zestaw 1836/2000. Gate kwalifikacji: True. Wdrożenie w panelu: nie.

Krzywe: constant: 100/100, monotonic: 100/100, periodic: 100/100, quadratic_turn: 100/100, absolute_turn: 100/100, quartic_turn: 100/100, unseen_smooth_absolute: 100/100.
Pełne wyniki zachowania wcześniejszych umiejętności, stresu i progów w CHECKPOINT.json i raporcie przy modelu. Etykieta zwrotu nie zastępuje obliczenia pochodnej i kontroli dziedziny.

## Kolejny trening: kierunek bazowego przebiegu

Model TSI-SIGNALS-TURNING-f3792b5d, 44357 parametrów, dodatkowa etykieta minimum/maksimum bazowej składowej. Test 2000 nowych okien: micro-F1 95.32%, pełny zestaw 1739/2000. Gate kwalifikacji: True. Wdrożenie w panelu: tak.

Krzywe: constant: 100/100, linear: 100/100, quadratic_monotonic: 100/100, exponential: 100/100, log: 100/100, reciprocal: 100/100, sigmoid: 99/100, power: 100/100, periodic: 100/100, quadratic_turn: 100/100, absolute_turn: 100/100, quartic_turn: 100/100, Gaussian_peak: 100/100, rational_peak: 100/100, root_cusp: 100/100.
Pełne wyniki zachowania wcześniejszych umiejętności, stresu i progów w CHECKPOINT.json i raporcie przy modelu. Etykieta zwrotu nie zastępuje obliczenia pochodnej i kontroli dziedziny.

V9 rozszerza rodziny o logarytmy, odwrotności i pojedyncze piki; wyniki poszczególnych rodzin, retencji i kontroli dawnych błędów są w artifacts_turning_v9/report.json, transfer-v9.json i new-shapes-v9.json. V9 jest dostępny w panelu jako Sygnały ogólne — seria JSON, z opisem PL/EN i wykresem. Solver całek pozostaje bez zmian.
