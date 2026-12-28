# Podgląd i wydajność warsztatu

## Warsztat — podgląd przykładów i szybkość, 18 października 2026

Kliknięcie przykładu od razu pokazuje jego cel i równanie, zaznacza wybrany przycisk oraz usuwa wynik poprzedniego zadania. Wynik i wykres pojawiają się po obliczeniu. Podczas trwającego obliczenia wybór przykładu jest zablokowany, aby poprzedni wynik nie nadpisał nowego wyboru. Komunikaty podglądu działają PL/EN.

Dla jawnych obsługiwanych poleceń i wielomianów stopnia do 6 dodano ścieżkę korzystającą bezpośrednio z istniejącego solvera i danych wykresu. Nie uruchamia ona ciężkiego wyboru narzędzia ani nie zapisuje zbędnego PNG dla wykresu rysowanego przez dashboard. Zmieniony wzór jest rzeczywiście przeliczany; nie używa zapisanej odpowiedzi przykładu. Pozostałe polecenia zachowują dotychczasową ścieżkę. Mianowniki zawierające x i inne konstrukcje wymagające szerszej kontroli dziedziny nie są przejmowane przez tę optymalizację.

Pomiar HTTP dla x²−64: przed zmianą 5.527 s; pierwsze obliczenie po ponownym uruchomieniu 2.539 s. Trzy kolejne sprawdzone zadania: 0.008–0.018 s. Są to pojedyncze pomiary lokalne, nie gwarancja czasu dla dowolnego zadania.

Weryfikacja: 19/19 testów szybkiej ścieżki; cztery poprawne odpowiedzi HTTP (równanie z wykresem, same pierwiastki, sam wykres, zmienione równanie x²−81). Sprawdzono też w przeglądarce natychmiastową zmianę opisu bez uruchamiania analizy i rzeczywiste obliczenie pierwiastków −8 i 8 z wykresem.
