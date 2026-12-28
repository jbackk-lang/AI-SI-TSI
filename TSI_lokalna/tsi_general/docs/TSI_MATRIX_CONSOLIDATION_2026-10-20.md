# Konsolidacja matryc i pamięci TSI — 20 października 2026

## Wdrożone usprawnienia pamięci

Filtrowanie źródeł odbywa się w SQLite; ostatnia odpowiedź pobierana jest jednym zapytaniem, bez dekodowania całej historii. Wspólna pamięć podręczna słownika przechowuje reprezentacje pojęć i odświeża je po zmianie pliku. Notatki i fakty pozostają edytowalne, wersjonowane i powiązane ze źródłami.

Przeszło 7 kontroli odczytu pamięci, 6 kontroli integralności i sesji, 4 kontrole pamięci słownika, 51 testów modułu oraz 2 kontrole API odpowiedzi i ponownego audytu. Pomiary syntetyczne wykazały przyspieszenie wybranych operacji; nie jest to pomiar przyspieszenia całej aplikacji.

## Trening konsolidacyjny

Utworzono kandydata o 478 386 parametrach: adapter wejściowy, reprezentacje z kontekstu H512 (1024 składowe z dwóch kierunków), uczona pamięć kolejności, wspólnie dostrajany transformer i głowice wyjściowe ról/celów/danych. Samych wag H512 nie zmieniono.

Zbiory: 258 treningowych, 31 walidacyjnych, 84 testowe; rozdział według pełnych macierzy wejściowych. Nauczycielem jest ograniczona gramatyka obecnego czytnika. Nie jest to sprawdzian dowolnego języka. Najlepszy checkpoint wybrano według straty walidacyjnej przed oceną testu; trening przerwano po co najmniej 600 krokach, gdy strata walidacyjna wzrosła i nie poprawiała się względem kroku 250. Pierwsza próba bazowa zakończyła się błędem technicznym tensora, poprawionym przed ponowieniem.

Wynik testu: **48/84 pełnych zgodności**, w tym role 73/84, cele 63/84, wymagane dane 55/84 i decyzja o wykonaniu 71/84. Wystąpiło **5 błędnych akceptacji**. Zachowane wcześniejsze zestawy: **960/960, 720/720 i 640/640**.

**Kandydat nie został wdrożony.** Aktywny H512 i dotychczasowy transformer pozostają zachowane. Jest to eksperyment współdzielenia reprezentacji, nie zakończona konsolidacja wszystkich wag rdzenia.

## Następny etap

Rozbudować trening rozróżniania celu, warunku i polecenia wykluczonego, z niezależnymi etykietami oraz nowym odłożonym testem. Jawnej macierzy wymagań nie trzeba uczyć jako niezależnej, potencjalnie sprzecznej odpowiedzi: należy powiązać ją z celem jako wspólną warstwę o kontrolowanej strukturze. Zachować reprezentacje i odtwarzanie wcześniejszych zadań. Dotychczasowy test 84 przykładów służy teraz analizie błędów i regresji, nie kolejnym twierdzeniom o niezależnej generalizacji.
