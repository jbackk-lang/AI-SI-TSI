# Wznowienie eksperymentu językowego TSI

Stan: 17 października 2026. Eksperyment oddzielony od aktywnego czytnika i pierwotnych wag TSI.

## Co zostało wykonane

- Pamięć leksykalna: 67 pojęć, 310 form, 13 cech. Macierze kwantyzowane zachowują wyniki referencyjne. Trzy autorskie zestawy rozwojowe: 41/41, 20/20, 20/20 po poprawkach. Nie są niezależnym egzaminem znajomości języka.
- Nadrzędna macierz 1 kontroluje budowę zdania i korzysta z podrzędnych analiz części mowy, odmiany i funkcji słów. Zasób obejmuje przykłady wszystkich 10 części mowy, lecz jest mały i ręcznie opisany. Cztery kontrolowane wzorce składniowe. Niepełne i sprzeczne interpretacje są odrzucane.
- Rzeczywiście wytrenowany osobny generator zdań: warunkowy GRU, 12 548 parametrów, seed 20261017. 52 przykłady treningowe i 12 odłożonych kombinacji. Po 216 epokach: trening 52/52, odłożony test 12/12 identycznych zdań i zachowanego znaczenia; przed treningiem 0/12. Kryterium zatrzymania korzystało wyłącznie ze straty treningowej.
- Generator uczy się polskich poleceń dotyczących dna i pokrywki: odmiany, negacji, synonimów i szyku. Nauczyciel jest regułowy, zbiór syntetyczny. Taki wynik nie potwierdza znajomości dowolnych słów ani swobodnej rozmowy.
- Mówienie oznacza obecnie formułowanie tekstu wypowiedzi. Synteza głosu i rozpoznawanie mowy nie są wdrożone.

## Pliki i odtworzenie

W katalogu `code/manager/`: `lexical_matrix_memory.py`, `language_matrix_layers.py`, `language_foundation_lexicon.json`, `controlled_language_writer.py`.

W `code/manager/writer_experiment/`: `writer.pt` (osobne wagi), `dataset.json` (podział train/test), `report.json` (wszystkie wygenerowane odpowiedzi, także punkt początkowy).

Ponowny trening: `python code/manager/controlled_language_writer.py --out code/manager/writer_experiment`.
Kontroler: `python code/manager/language_matrix_layers.py "Nie dodawaj pokrywki, a dno uwzględnij."`.
Testy: `python -m pytest code/manager/tests/test_language_matrix_layers.py code/manager/tests/test_lexical_matrix_memory.py -q`.

## Następny etap

1. Zamrozić nowy niezależny zestaw: inne obiekty i liczby, pytania, zdania oznajmujące oraz połączone warunki. Zachować wyniki pierwszej próby przed poprawkami.
2. Rozbudować nauczyciela o te konstrukcje, z zachowaniem kontroli sensu tekst → struktura → tekst → struktura. Nie liczyć odrzuconej wypowiedzi jako sukcesu generatora.
3. Dodać zestaw walidacyjny i porównać kilka seedów treningu. Obecny sukces dotyczy jednego seeda i niewielkiego podziału kombinacji.
4. Przygotować publiczne podsumowanie i paczkę portable dopiero po szerszej walidacji. Te nowe eksperymenty nie zostały jeszcze dołączone do ZIP ani publicznie wypchnięte.
5. Adapter do właściwego rdzenia TSI wymaga osobnego uczenia i testów. Nie podłączać arbitralnie nowych 13 cech do istniejącej przestrzeni rdzenia.

## Weryfikacja

Przed dodaniem kontrolera zdań pełna regresja: 1157 testów. Nowy kontroler: 11/11 testów (odmiana, negacja, szyk, sprzeczności, nieznane słowo, nadrzędna macierz). Pełną regresję z nowymi modułami należy jeszcze uruchomić. Dashboard nie korzysta jeszcze z tego generatora.


## Kontynuacja 18.10.2026

Zapisano trzy starty wspólnego czytnika/generatora oraz trzy starty bezpieczniejszego generatora z kopiowaniem danych. Nieudane pierwsze wersje pozostają w `quantity_experiment/` i `slot_copy_experiment/`; kolejne w katalogach z końcówką `_v2`. Nowy punkt wejścia: `code/manager/language_communication.py`. Szczegóły, wyniki, ograniczenia i polecenia: [Czytanie i pisanie](JEZYK_CZYTANIE_PISANIE_2026-10-18.md).

Wynik 768/768 dotyczy kopiowania danych w znanej gramatyce, nie rozumienia 768 dowolnych zdań. Niezależny sprawdzian nowej gramatyki jest nadal do wykonania. Nie włączono nowych modeli do aktywnego dashboardu ani właściwego rdzenia.

Weryfikacja kontynuacji: 1897 różnych testów przeszło w dwóch częściach, końcowa zmiana zapisu dodatkowo 229/229. Konfiguracja testów ustawia względną lokalizację adaptera. Polecenie całego zestawu: `python -m pytest code/manager -q`.


## Zwiększenie pojemności — zapis końcowy

Model eksperymentalny 52 628 → 253 668 parametrów. Trzy starty: większy z powtórkami utrzymał 12/12 starych i 13/13 nowych znaczeń. Bez powtórek oba rozmiary zapomniały stare polecenia (0/12). Małe znane zestawy, bez twierdzenia o pełnym języku. Zapisano wszystkie wagi i wyniki w `rehearsal_experiment` i `rehearsal_capacity192`. Szczegóły i odtworzenie w dokumencie czytania/pisania. Dodatkowe 3 testy rozdzielenia danych przeszły; łączny zakres regresji wynosi 1900 różnych testów.


## Aktualizacja: właściwy rdzeń H512 jest aktywny

`code/tsi_core/active_system.json` wskazuje nowy checkpoint. Nie mylić go z aktywnym generatorem językowym 253 668 parametrów. Bieżący rdzeń z pamięcią/logiką: 2 168 274 parametrów. Słownik i zatwierdzone lekcje mają wspólną pamięć `runtime/tsi_memory.sqlite`; dane użytkownika pozostają poza archiwum. Szczegóły, status i ograniczenia: [Rdzeń i pamięć](RDZEN_I_PAMIEC_2026-10-18.md). Nowego odczytu używa istniejąca strona Zadań tekstowych.
