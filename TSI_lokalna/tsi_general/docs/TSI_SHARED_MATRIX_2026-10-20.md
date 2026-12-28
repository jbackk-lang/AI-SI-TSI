# TSI — wspólny moduł matrycowy

Stan: 20 października 2026. Wersja 0.4.0. Wspólna biblioteka `tsi_shared` dla walidatora, MUZ i repozytoriów analizy sygnałów. Moduł działa na jawnie przekazanych zadaniach; nie zastępuje wag H512 i nie udaje uniwersalnego rozumienia tekstu.

## Co jest wspólne

- Jeden protokół `tsi.task_matrix/1` i macierz wymaganych ról: wiersz = zdolność, kolumna = rola danych.
- Zależności liniowe `A·x=b` z jawnymi nazwami zmiennych, jednostkami i źródłami każdego równania. Dokładna eliminacja na ułamkach i sprawdzenie przez podstawienie.
- Rozróżnienie wyniku jednoznacznego, sprzeczności i brakujących zależności. T/F/U dotyczy podanego układu, a nie prawdziwości opisu świata.
- Kontrakty `math.linear`, `math.academic`, `muz.budget`, `signal.analyze`.
- Adaptery wykorzystujące istniejące narzędzia i wagi. Niedostępny adapter jest zgłaszany; nie zastępuje się go wymyślonym wynikiem.

## Podłączenie do aplikacji

Biblioteka jest kopiowana w identycznej wersji do lokalnych projektów. Import: `from tsi_shared import MatrixCore`. Wspólna fabryka `tsi_shared.adapters.create_core` przyjmuje `academic=True`, `signal_root` oraz opcjonalny `context_loader` MUZ. Ścieżki importu specjalistów ustawia aplikacja gospodarza. MUZ przekazuje identyfikator kontekstu; lokalny loader pobiera rzeczywiste rekordy i buduje dotychczasowy kontekst MUZ. Model językowy nie tworzy rekordów bankowych.

Wywołanie podstawowe z JSON: `python -m tsi_shared`. Ten tryb zawiera rozwiązywanie zależności liniowych; pozostałe adaptery aplikacja rejestruje fabryką. Nie zmieniono domyślnych tras dashboardów ani czytnika akademickiego V2. Dodano natomiast wewnętrzną gałąź `TSISystem.shared_matrix` i wywołanie `matrix_reply(packet)` w dotychczasowym rdzeniu, bez zmiany wcześniejszej metody `reply`. Biblioteka nie uruchamia automatycznie treningu i nie zmienia istniejących wag.

Przykładowe wejście, suma i różnica dwóch liczb:

```json
{
  "schema": "tsi.task_matrix/1",
  "goal": "math.linear",
  "interpretation": "explicit",
  "sources": ["formularz zadania"],
  "slots": {
    "variables": [{"id": "x", "unit": "1"}, {"id": "y", "unit": "1"}],
    "relations": [
      {"coefficients": {"x": 1, "y": 1}, "rhs": 13, "unit": "1", "source": "suma"},
      {"coefficients": {"x": 1, "y": -1}, "rhs": 3, "unit": "1", "source": "różnica"}
    ]
  }
}
```

Wynik: `x=8`, `y=5`, oba błędy podstawienia równe zero. Dla kwot można użyć `PLN`, dla długości `m`. Współczynniki są bezwymiarowe; każdy wiersz wymaga zgodnych jednostek. Konwersja jednostek musi nastąpić jawnie przed utworzeniem relacji. Liczby dziesiętne przekazujemy tekstem, np. `"0.1"`, aby nie tracić dokładności. Ułamek `2/7` pozostaje dokładnie `2/7`.

`interpretation="explicit"` oznacza jawnie wprowadzone dane. `confirmed` oznacza interpretację potwierdzoną przez aplikację/użytkownika. Sama propozycja czytnika nie jest potwierdzeniem: bez niego moduł zwraca `needs_confirmation`. To kontrakt wewnętrznego API, nie mechanizm uwierzytelniania.

## Sprawdzenie

21/21 testów wspólnego modułu: liczby dokładne, jednostki, braki, sprzeczności, odrzucenie niejawnej interpretacji, nieznanych zmiennych i wykonywalnego tekstu.

4/4 prób integracyjnych na danych syntetycznych: rzeczywisty wyznacznik, rzeczywista całka, aktywny uczony moduł sygnałów i budżet MUZ z brakującym saldem. Test MUZ potwierdza brak fikcyjnego salda i brak działań zewnętrznych. Próby integracyjne potwierdzają połączenie, nie pełną jakość wszystkich zadań danej dziedziny.

## Dalsza praca

### Docelowa odpowiedzialność TSI

Wspólny moduł ma docelowo wykonywać pracę w trzech rolach, a nie tylko kierować żądania do narzędzi:

| Rola | Docelowa praca | Co trzeba udowodnić w sprawdzianach |
|---|---|---|
| Analityk sygnałów | Kontrola danych i próbkowania, rozpoznanie przebiegu, porównanie hipotez, objaśnienie, raport i nadzór | Rzeczywiste nieznane sygnały, szum, braki, pominięte zdarzenia i fałszywe alarmy; zgodność wyjaśnień z danymi |
| Zarządca MUZ | Zarządzanie dokumentami i danymi, uzgodnienie sald, zobowiązania, budżet, scenariusze, korekty i ciągły nadzór | Nowe dokumenty, duplikaty i poprawki, dokładny bilans, prognozy sprawdzone na późniejszych danych i odzyskiwanie stanu |
| Wykładowca przedmiotu | Wyjaśnienie pojęć, dobór metody, uzasadnione kroki, grafika, diagnoza błędu, ćwiczenia i pamięć postępów | Nowe rodziny zadań, poprawność każdego kroku, dziedzina, błędne przekonania ucznia i rozmowa uzupełniająca |

Definicje ról oraz wspólna macierz kompetencji są dostępne jako `tsi_shared.roles.role_matrix()`. Mają status **celu**, a nie świadectwa osiągniętych umiejętności. Próby 21+4 nie kwalifikują TSI jako samodzielnego analityka, zarządcy lub wykładowcy. Sprawdzian czytnika 24/24 pozostaje osobnym warunkiem odczytu, a nie certyfikatem tych trzech ról.

Czytnik ma wytwarzać ten sam format ról i zależności niezależnie od aplikacji. Wymaga treningu na zróżnicowanych dziedzinach i niezależnych sprawdzianów. Obecne matryce językowe można wykorzystać jako wejście i kontrolę zgodności. Samo zapisanie wymagań w macierzy nie uczy nowych znaczeń ani nie sprowadza dowolnej nieliniowości do dokładnego układu liniowego.

## Trening wspólnej gałęzi — 20 października 2026

Kontynuowano własny transformer kontekstu TSI. Dodano wyjście czterech stanów: potwierdzenie, zaprzeczenie, brak informacji, sprzeczność. Zachowano poprzednie wyjście T/F/U. Nowa gałąź ma **266 907 parametrów**; nie zastępuje wag H512.

- Trening: 2400 syntetycznych przykładów relacji; zbiór rozwojowy: 480; odłożony sprawdzian: **713/720 (99,03%)**.
- Umowne obszary danych: wykładowca **236/240**, MUZ **239/240**, sygnały **238/240**. Są to sprawdziany zgodności jawnych faktów z tych obszarów, a nie sprawdziany pełnej pracy wykładowcy, zarządcy czy analityka.
- Potwierdzenia **180/180**, zaprzeczenia **180/180**, braki **180/180**, sprzeczności **173/180**. Siedem sprzeczności sieć uznała za brak informacji; błędów tych nie ukryto.
- Retencja oryginalnego transformera: **640/640 przed i po treningu**. Wybrano krok 225 na podstawie straty rozwojowej; wyniki testowe nie służyły do wyboru wag.
- Dodatkowo **24/24** prób działania gałęzi, z pustym kontekstem, danymi rozpraszającymi i rozbieżnością roli lub zakresu. W tych próbach sieć i kontrola dokładna były zgodne.

`MatrixCore()` ładuje wewnętrznie zakwalifikowaną gałąź z lokalnego pakietu; udostępnia ją jako `evidence.check`. Wejście to jawne fakty: `entity`, `relation`, `value`, `scope`, `positive`, `source`, oraz zapytanie o konkretną relację. Każdy wynik zawiera osobno przewidywanie sieci, dokładny audyt i wskazane źródła. Przy rozbieżności audyt nie przedstawia wyniku sieci jako potwierdzonego.

Jest to **suma modułów we wspólnym rdzeniu wykonawczym**. Nie dokonano wspólnego treningu wag H512 i transformera. Dane ról i zakresu przekazuje adapter; model nie rozpoznaje tu samodzielnie dowolnego tekstu, nie diagnozuje fizycznej przyczyny sygnału i nie prowadzi jeszcze pełnego wykładu.

## Kryterium docelowe: samodzielność

Celem jest wykonanie pracy w roli analityka, zarządcy lub wykładowcy: plan → wykonanie → sprawdzenie → zapis stanu → kontynuacja. Oceniać należy liczbę poprawnie zakończonych zadań bez pomocy, konsultacji, błędnych samodzielnych działań oraz skuteczność wznowienia po przerwaniu i konsultacji.

Opcjonalna konsultacja z AI ma dotyczyć konkretnej trudności. Pakiet powinien zawierać cel, dane źródłowe, wykonane kroki, problem i pytanie. Odpowiedź konsultanta wymaga sprawdzenia przed zastosowaniem i wznowieniem pracy. Nie podłączono zewnętrznego AI; zapisano cel architektury i kryteria oceny. Obecny trening relacji oraz biblioteka matrycowa nie są jeszcze kompletnym wykonawcą takiego cyklu.

## Kontynuacja V2

Nowe wagi `TSI-SHARED-EVIDENCE-bc8e21c9`: 960/960 na nowym sprawdzianie relacji; poprzednie wagi na tym samym zestawie 884/960. Retencja wcześniejszych relacji 720/720, oryginalnego T/F/U 640/640. Zakres pozostaje ograniczony do uporządkowanych faktów.

## Wykonanie planów i wznowienie pracy — 20 października 2026

Dodano `WorkflowRunner` i wewnętrzne `TSISystem.workflow_reply`: wykonanie jawnego planu, niezależne sprawdzenie kroków, trwały zapis, wznowienie oraz przygotowanie pytania o brakujące dane lub konsultację. Wyniki kontroli: 37/37 testów modułu i wykonawcy, 12/12 prostych zadań rzeczywistych narzędzi i 3/3 dwukrokowych planów z przerwaniem i wznowieniem. Plan dostarcza aplikacja; to jeszcze nie swobodne planowanie z dowolnego tekstu. Nie podłączono zewnętrznego AI.

## Plan z polecenia — matryce wejścia i wyjścia

Dodano matrycowy czytnik celu oraz planowanie według wymagań i rezultatów narzędzi. Pełny przepływ: 32/32 przypadki kontrolne, w tym24/24 matematyczne, bez planów wykonawczych dla16 poleceń negatywnych. Testy:48/48. Osobny uczony klasyfikator celu nie przeszedł kwalifikacji i pozostaje wyłączony. Zakres obejmuje znane pojęcia i jawne dane; nie jest to dowód rozumienia dowolnego polecenia.
