# TSI 1.4

**TSI — lokalny system asystujący do nauki, analizy i pracy z informacją.**

To repozytorium udostępnia kod źródłowy projektu TSI 1.4 oraz materiały potrzebne do jego przeglądu i dalszego rozwoju.

## Wydanie 1.4

Publikacja pakietu TSI 1.4 jest przygotowywana. Pliki do pobrania zostaną udostępnione na stronie [Releases](https://github.com/jbackk-lang/AI-SI-TSI/releases) po zakończeniu wysyłania i sprawdzeniu wszystkich zasobów.

Do czasu zakończenia tej kontroli nie traktuj wydania jako opublikowanego ani zweryfikowanego.

## Co zawiera projekt

- rdzeń TSI i moduły obliczeniowe;
- obsługę rozmowy, kontekstu i pamięci;
- mechanizm informacji zwrotnej oraz korekty odpowiedzi;
- eksport zweryfikowanych korekt do danych przygotowywanych do treningu;
- integrację agenta i przepływy zadań;
- testy, raporty audytowe i materiały odtworzeniowe.

## Korekta odpowiedzi i uczenie

TSI może zapisać jawną korektę odpowiedzi i wykorzystać ją przy ponownym zadaniu tego samego, znormalizowanego pytania. Korekty są wersjonowane. Sam zapis korekty nie zmienia wag modelu.

Dopuszczenie przykładu do danych treningowych wymaga osobnej weryfikacji, źródła dowodowego i kontroli konfliktów. Eksport danych nie uruchamia automatycznie treningu.

## Instalacja i uruchomienie

Repozytorium zawiera kod źródłowy, ale samo pobranie archiwum nie gwarantuje poprawnego uruchomienia na każdym komputerze. Przed uruchomieniem zapoznaj się z instrukcjami i zależnościami w odpowiednim katalogu projektu.

Pełny test instalacyjny end-to-end na Windows pozostaje osobnym zadaniem. Testy CI nie zastępują testu aplikacji na docelowym komputerze.

## Stan prac i przegląd kodu

- Główna gałąź importu: [import/tsi-lokalna-2026-12-28](https://github.com/jbackk-lang/AI-SI-TSI/tree/import/tsi-lokalna-2026-12-28).
- [Pull request #1 — główny import TSI 1.4](https://github.com/jbackk-lang/AI-SI-TSI/pull/1) pozostaje otwarty do przeglądu.
- [Pull request #2 — uzupełnienia i odzyskane komponenty](https://github.com/jbackk-lang/AI-SI-TSI/pull/2) pozostaje otwarty.
- Zmiany nie są scalone z `main`. Nie należy zakładać, że kod przeszedł pełną walidację instalacyjną.

## Licencje i pochodzenie

Przed ponownym wykorzystaniem kodu, modeli lub danych sprawdź licencje i informacje o pochodzeniu w odpowiednich katalogach. Licencje komponentów zewnętrznych mogą różnić się od licencji kodu TSI.
