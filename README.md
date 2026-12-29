# TSI 1.4

**TSI — lokalny system asystujący do nauki, analizy i pracy z informacją.**

To repozytorium udostępnia kod źródłowy TSI 1.4 oraz materiały do jego przeglądu, uruchamiania i dalszego rozwoju. Projekt obejmuje rdzeń systemu, moduły obliczeniowe, obsługę dialogu, pamięć, mechanizm informacji zwrotnej oraz przepływy zadań.

## Wydanie 1.4

<badge>Wydanie opublikowane</badge>

Oficjalne wydanie: **TSI 1.4**, tag `tsi-1.4-2026-12-29`.

- [Strona wydania i pliki do pobrania](https://github.com/jbackk-lang/AI-SI-TSI/releases/tag/tsi-1.4-2026-12-29)
- [Archiwum kodu źródłowego TSI-1.4-source.zip](https://github.com/jbackk-lang/AI-SI-TSI/releases/download/tsi-1.4-2026-12-29/TSI-1.4-source.zip)
- [Sumy kontrolne SHA-256](https://github.com/jbackk-lang/AI-SI-TSI/releases/download/tsi-1.4-2026-12-29/TSI-1.4-SHA256SUMS.txt)
- [Informacje o wydaniu](https://github.com/jbackk-lang/AI-SI-TSI/releases/download/tsi-1.4-2026-12-29/TSI-1.4-RELEASE-NOTES.md)

SHA-256 archiwum `TSI-1.4-source.zip`:

```
89e701b0b982c081c7248825a47cd36c2df52200e3d1bc04c2271b9631944cfd
```

Przed użyciem pobranego archiwum sprawdź jego sumę kontrolną względem pliku `TSI-1.4-SHA256SUMS.txt`.

## Główne elementy

- **Rdzeń TSI** — podstawowe mechanizmy systemu i współpraca modułów.
- **Moduły obliczeniowe** — wyspecjalizowane komponenty realizujące zadania.
- **Dialog i kontekst** — obsługa rozmowy oraz kontekstu bieżącego zadania.
- **Pamięć** — zapisywanie i odczytywanie informacji wykorzystywanych przez system.
- **Informacja zwrotna** — jawne zgłaszanie korekt odpowiedzi i ich wersjonowanie.
- **Przygotowanie danych** — eksport zweryfikowanych przykładów do osobnego etapu kontroli danych treningowych.
- **Agent i przepływy zadań** — wykonywanie zadań zgodnie z przygotowanym planem.
- **Testy i audyty** — testy modułów, raporty oraz materiały związane z odzyskiwaniem i kontrolą projektu.

## Pamięć, korekta odpowiedzi i trening

TSI obsługuje jawną informację zwrotną. Zapisana korekta może zostać wykorzystana przy ponownym zadaniu tego samego, znormalizowanego pytania. Korekty są wersjonowane; nowsza zaakceptowana korekta dla tego samego pytania zastępuje wcześniejszą. Nie oznacza to automatycznego uogólniania korekty na podobne pytania.

Obowiązują oddzielne etapy:

1. zapis informacji zwrotnej;
2. weryfikacja poprawności korekty i jej źródła;
3. kontrola konfliktów oraz kwalifikacja przykładu;
4. eksport zatwierdzonych danych do przygotowanego zbioru.

Sam zapis korekty ani eksport danych **nie zmieniają wag modelu i nie uruchamiają treningu**. Automatyczny trening jest wyłączony. Wagi modelu pozostają na stanie wskazanym w dokumentacji projektu (krok 5217); to wydanie nie wdraża nowego checkpointu treningowego.

Dane z informacji zwrotnej nie powinny być traktowane jako prawdziwe wyłącznie dlatego, że zostały zgłoszone przez użytkownika. Przed wykorzystaniem ich do uczenia wymagają niezależnej weryfikacji.

## Instalacja i uruchomienie

Repozytorium zawiera kod źródłowy i materiały projektu. Sposób uruchomienia zależy od wybranego komponentu oraz jego zależności. Przed uruchomieniem:

1. pobierz wydanie lub sklonuj repozytorium;
2. zapoznaj się z instrukcjami w katalogu odpowiedniego komponentu;
3. sprawdź wymagane wersje Pythona, bibliotek i dostępność wymaganych zasobów modelu;
4. uruchom najpierw testy przewidziane dla danego komponentu;
5. dopiero potem wykonaj próbę uruchomienia aplikacji.

**Ograniczenie walidacji:** testy CI potwierdzają działanie określonych ścieżek i modułów, ale nie zastępują pełnego testu instalacyjnego end-to-end na docelowym komputerze z Windows. Pełna regresja całej aplikacji na Windows pozostaje do wykonania. Nie należy utożsamiać zaliczonych testów modułowych z potwierdzeniem bezproblemowego działania każdej funkcji całego systemu.

## Stan kodu i przegląd

Prace importowe są udostępnione do przeglądu na osobnej gałęzi:

- [Gałąź import/tsi-lokalna-2026-12-28](https://github.com/jbackk-lang/AI-SI-TSI/tree/import/tsi-lokalna-2026-12-28)
- [PR #1 — główny import TSI 1.4](https://github.com/jbackk-lang/AI-SI-TSI/pull/1)
- [PR #2 — uzupełnienia i odzyskane komponenty](https://github.com/jbackk-lang/AI-SI-TSI/pull/2)

PR-y pozostają otwarte do niezależnego przeglądu. Zmiany nie zostały scalone z `main`. Przed scaleniem należy zakończyć przegląd kodu, audyt zależności i licencji oraz brakujące testy instalacyjne i regresyjne.

## Bezpieczeństwo, licencje i pochodzenie

- Nie publikuj tokenów, haseł, kluczy API ani prywatnych danych w repozytorium.
- Przed ponownym wykorzystaniem kodu, modeli lub zbiorów danych sprawdź ich pochodzenie i warunki licencyjne.
- Licencje komponentów zewnętrznych, modeli i danych mogą różnić się od licencji kodu TSI.
- Nie zakładaj, że prawo do używania kodu oznacza automatycznie prawo do redystrybucji każdego dołączonego modelu lub zbioru danych.

## Zgłaszanie problemów

Zgłaszając błąd, podaj:
- system operacyjny i wersję Pythona;
- nazwę komponentu oraz sposób jego uruchomienia;
- dokładny komunikat błędu i kroki pozwalające go odtworzyć;
- informację, czy problem występuje również po wykonaniu testów danego komponentu.

Nie dołączaj sekretów, prywatnych danych ani nieocenzurowanych plików konfiguracyjnych.
