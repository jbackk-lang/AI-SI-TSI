# TSI 1.4

**TSI — lokalny system asystujący do nauki, analizy i pracy z informacją.**

Repozytorium udostępnia aktualny kod projektu TSI 1.4 oraz materiały potrzebne do jego przeglądu i dalszego rozwoju.

## Aktualny stan

- Kod źródłowy TSI 1.4 został opublikowany w gałęzi [import/tsi-lokalna-2026-12-28](https://github.com/jbackk-lang/AI-SI-TSI/tree/import/tsi-lokalna-2026-12-28).
- [Pull request #1 — TSI 1.4: kod, rdzeń i integracja agenta](https://github.com/jbackk-lang/AI-SI-TSI/pull/1) zawiera główny import projektu i pozostaje otwarty do przeglądu.
- [Pull request #2 — uzupełnienia i odzyskane komponenty](https://github.com/jbackk-lang/AI-SI-TSI/pull/2) zawiera dodatkowe materiały.
- Zmiany nie zostały scalone z `main`. Gałęzie i pull requesty są dostępne do niezależnego sprawdzenia.

## Główne elementy

- rdzeń i moduły obliczeniowe TSI;
- obsługa rozmowy, kontekstu i pamięci;
- mechanizm informacji zwrotnej i korekty odpowiedzi;
- eksport zweryfikowanych korekt do danych przygotowywanych do treningu;
- integracja agenta i przepływów zadań;
- testy, raporty audytowe i materiały odtworzeniowe.

## Korekta odpowiedzi i uczenie

TSI może zapisać jawną korektę odpowiedzi i wykorzystać ją przy ponownym zadaniu tego samego, znormalizowanego pytania. Korekty są wersjonowane. Sam zapis korekty nie zmienia wag modelu.

Dopuszczenie przykładu do danych treningowych wymaga osobnej weryfikacji, źródła dowodowego i kontroli konfliktów. Eksport danych nie uruchamia automatycznie treningu.

## Instalacja i uruchomienie

Repozytorium zawiera kod źródłowy. Nie należy traktować samego pull requestu jako gotowego, zweryfikowanego instalatora dla Windows. Przed uruchomieniem należy zapoznać się z instrukcjami i zależnościami w odpowiednim katalogu projektu. Pełny test instalacyjny end-to-end na Windows pozostaje osobnym zadaniem.

## Weryfikacja

Wyniki testów i zakres przeprowadzonych kontroli są opisane w pull requestach oraz dołączonych raportach. Testy CI nie zastępują pełnego testu aplikacji na docelowym komputerze.

## Licencje i pochodzenie

Przed ponownym wykorzystaniem kodu, modeli lub danych należy sprawdzić licencje i informacje o pochodzeniu w odpowiednich katalogach. Licencje komponentów zewnętrznych mogą różnić się od licencji kodu TSI.

## Wydania

Opublikowane paczki i pliki do pobrania będą dostępne na stronie [Releases](https://github.com/jbackk-lang/AI-SI-TSI/releases).
