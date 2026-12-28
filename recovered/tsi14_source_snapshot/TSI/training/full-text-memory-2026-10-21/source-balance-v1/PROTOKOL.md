# Trening generatora: niezależność od etykiety źródła

## Wykryty błąd

W pierwotnych próbkach rozwojowych wszystkie definicje wskazywały S1. W treningu wybór identyfikatora był również powiązany z formą pytania. To pozwalało uzyskać dobry wynik bez poprawnego odczytu treści.

W próbie czterech przykładów usunięcie lub zmiana widocznego S1 na A nie usunęła zwyczaju dopisywania S1. Zamiana S1 i S2 pogorszyła wybór źródła z 4/4 do 2/4. Dwa proste fakty nadal zachowały treść odpowiedzi; dwie definicje po zamianie korzystały z niewłaściwego źródła. Była to diagnostyka kopii eksperymentalnej, nie całego działającego TSI.

## Zmiana danych i trening

- Każdy dodatni przykład występuje z identyfikatorem S1 i S2, niezależnie od formy pytania.
- Dla dwóch dokumentów dodano odwróconą kolejność dokumentów z zachowaniem ich identyfikatorów.
- Definicje: 1200 przykładów S1 i 1200 S2; fakty: 216 S1 i 216 S2.
- Zachowano przykłady braku źródła, rozmowy i wcześniejszych instrukcji.
- Trening zmienia wagi całego własnego dekodera i uczonych połączeń. Zachowany wcześniejszy H512 pozostaje zamrożony.
- Nie usuwamy znaku S1 z wyjścia i nie podmieniamy automatycznie cytowania. Poprawę ma wykazać odpowiedź generatora.

## Sprawdzenie

Oddzielny zestaw 16 przykładów został zapisany przed poznaniem wyników kandydata. Zawiera nowe proste fakty i jawnie fikcyjne definicje oraz oba przypisania identyfikatorów. Nie służy do aktualizacji wag ani wyboru kroku treningu. Raport porównuje pełną odpowiedź, wybór źródła i poprawność cytowania. Ten mały test nie potwierdza ogólnego rozumienia języka.

Model działającej aplikacji nie jest podmieniany w trakcie eksperymentu. Wyniki końcowe: `report.json` oraz `independent-report.json`.
