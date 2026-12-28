# Gotowość do bezpiecznego połączenia korekt z treningiem — 2026-12-28

## Status testów bramki danych

GitHub Actions run 52380891530 zakończył się sukcesem. Uruchomiono 15 testów:
- 8 testów pamięci i obiegu korekt (w tym trwałość po odtworzeniu Store i resecie sesji),
- 3 testy eksportu staging,
- 4 testy osobnej bramki weryfikacji danych treningowych.

Wynik: **15/15 OK**. Log: https://github.com/jbackk-lang/AI-SI-TSI/actions/runs/52380891530

Bramka `feedback_training_gate.py` wymaga odrębnej decyzji `verified_for_training`, wskazania recenzenta i źródła dowodowego. Dzieli grupy znormalizowanych pytań na train/validation/hold_out, odrzuca konflikty odpowiedzi i nie uruchamia treningu.

## Wynik przeglądu istniejącego treningu

### `train_memory_rehearsal_v2.py`

- Skrypt nie czyta nowego staging JSONL ani wyniku `feedback_training_gate.py`.
- Ładuje `open-dialogue-2026-10-21/curated.json` i wybiera przykłady `authored_dialogue`.
- Protokół jawnie deklaruje `held_out_tests_used: false`.
- Używa `LearningController`, ale jego kryterium oceny to token edit distance odpowiedzi generowanych na tych samych przykładach treningowych.
- Trening dotyczy osobnego `DialogueReadout`; wspólny rdzeń jest zamrożony.
- Zapisuje kandydacki checkpoint w katalogu osobnego rehearsal; deklaruje `deployed: false`.

Wniosek: nie wolno podłączać zweryfikowanego zbioru do tego skryptu przez prostą zamianę pliku wejściowego. Nie ma tu niezależnego hold-out i ocena może mierzyć zapamiętanie przykładów.

### `LearningController`

Kontroler robi transakcyjny snapshot wag modułu, stanu optymalizatora Adam i stanu RNG PyTorch. Przy odrzuceniu przywraca te elementy i zmniejsza learning rate. Nie zapisuje jednak stanu generatora `random.Random` używanego przez rehearsal, więc rollback nie odtwarza całej deterministycznej trajektorii próbkowania.

Przed wykorzystaniem w nowym procesie trzeba rozszerzyć lub opakować transakcję tak, by snapshot obejmował także RNG Pythona oraz wszystkie stany losowe używane przez pipeline.

### `train_dialogue_readout.py`

Ten wcześniejszy skrypt ma rozdzielone `train`, `dev` i `test`, wybiera checkpoint na podstawie `dev` i nie używa `test` do selekcji. Nie korzysta jednak z `LearningController` i również nie czyta nowego zweryfikowanego zbioru. Może być wzorcem podziału danych, ale nie jest gotowym adapterem.

## Bloker źródłowy

Oba skrypty treningowe importują `joint_core` przez `from joint_core import restore_joint`. W sprawdzonym branchu importowym nie znaleziono `TSI_lokalna/tsi_native/joint_core.py`, `TSI_lokalna/tsi_general/joint_core.py` ani odpowiednika w `TSI_lokalna/app/tsi_shared`. Próba odczytu tych ścieżek zwraca 404, a listing katalogów nie ujawnił tego modułu.

To oznacza, że nie można obecnie potwierdzić, iż skrypt treningowy jest uruchamialny z samego eksportu repozytorium. Nie należy obchodzić tego braku przez tworzenie zastępczego rdzenia ani przez trenowanie na innym checkpointcie.

## Decyzja techniczna

Na tym etapie **nie podłączono** staging do trenera, nie uruchomiono treningu i nie zmieniono wag ani aktywnych checkpointów.

Bezpieczna kolejność dalszych prac:
1. odnaleźć i przywrócić właściwy, oryginalny moduł `joint_core` oraz potwierdzić jego zgodność z checkpointem używanym przez rehearsal;
2. dodać osobny loader wyłącznie dla schematu `tsi.verified-feedback-example/1`;
3. utrzymać hold-out całkowicie poza treningiem i wyborem checkpointu; używać go dopiero do końcowego raportu;
4. rozszerzyć transakcję rollback o Python RNG i pozostałe generatory;
5. trenować wyłącznie osobny `DialogueReadout` w nowym katalogu eksperymentu, z limitem kroków/czasu i zachowaniem baseline;
6. wdrożenie checkpointu pozostawić osobnej, jawnej decyzji.

**Status końcowy:** bramka korekt i danych — przetestowana; integracja z treningiem — zablokowana do czasu odzyskania właściwego `joint_core` i przygotowania niezależnego protokołu hold-out.


## Aktualizacja: odzyskanie oryginalnego joint_core — 2026-12-28

Odnaleziono właściwe źródło w repozytorium Belzi, w archiwum:

`docs/tsi_h512_audit/TSI_HANDOFF_CANONICAL/sources/tsi_h512_audit/TSI_1_4_punkty_wejscia_i_moduly_treningowe.zip`

Archiwum zawierało identyczne kopie `joint_core.py` dla TSI i MUZ oraz dla `app/tsi_shared/dual_task_runtime`. Oryginalny SHA-256 modułu to:

`90f6913be1ac2fbe98796831cefb5912e5f4f2ac569757c801a159c90de8f18d`

Przywrócono dwie kopie w branchu importowym:
- `TSI_lokalna/tsi_native/joint_core.py` — ścieżka używana przez `train_memory_rehearsal_v2.py`, który wykonuje `from joint_core import restore_joint`;
- `TSI_lokalna/app/tsi_shared/dual_task_runtime/joint_core.py` — oryginalna kopia dla runtime aplikacji.

Oryginalny moduł bazuje na istniejącym `definition_matrix_dual.py` i zachowuje obsługę formatów checkpointów, w tym `tsi_rehearsed_joint_v1`. Nie zastępowano go nową implementacją ani uproszczonym stubem.

Pierwszy CI sprawdził poprawność składni, dokładny SHA-256 oryginalnego `joint_core.py`, zgodność obu kopii i obecność zależności: **success** (run 52382078234). Drugi przebieg rozszerzył kontrolę o zgodność SHA-256 istniejących `dialogue_readout.py` i `learning_controller.py` z manifestem źródłowego archiwum. **Run 52382228936 zakończył się success** — trzy oryginalne moduły (`joint_core.py`, `dialogue_readout.py`, `learning_controller.py`) mają dokładnie te SHA-256, które zapisano w manifeście archiwum; obie kopie `joint_core.py` są identyczne.

Ważne ograniczenie: przywrócenie modułu i test statyczny nie oznaczają jeszcze dynamicznego uruchomienia treningu. Nie uruchomiono rehearsal, nie zmieniono wag ani aktywnych checkpointów. Nadal trzeba zbudować odrębny trening na schemacie `tsi.verified-feedback-example/1`, z niezależnym hold-out, porównaniem baseline/candidate i pełnym rollbackiem stanu losowego.

Tymczasowy workflow inspekcji archiwum został usunięty z repozytorium Belzi po pobraniu artefaktu; repozytorium nie zostało zaśmiecone narzędziem pomocniczym.


## Dodatkowa kontrola wejść treningowych

Przejrzano również `train_dialogue_readout.py`. Jest lepszym wzorcem protokołu niż rehearsal v2: ma rozdzielone `train`, `dev` i `test`, wybiera checkpoint po `dev` i nie używa `test` do selekcji. Nadal nie czyta jednak schematu `tsi.verified-feedback-example/1`.

Nie można jeszcze uruchomić ani tego skryptu, ani `train_memory_rehearsal_v2.py` z samego obecnego branchu: wymagane wejścia `tsi_native/joint-rehearsal-protected-v1/candidate.pt` i `tsi_native/open-dialogue-2026-10-21/curated.json` nie znajdują się pod wskazanymi ścieżkami w repozytorium. Aktywny H512 checkpoint wskazany przez `active_system.json` jest innym artefaktem; nie zakładam zgodności formatu i nie podmieniam go automatycznie.

Wniosek: źródło brakującego modułu zostało odzyskane i zweryfikowane, ale nie ma jeszcze kompletu właściwego checkpointu oraz danych rehearsal, więc dynamiczny test importu/treningu musi poczekać na te dokładne wejścia. Nie wolno zastępować ich checkpointem aktywnym tylko po to, aby skrypt ruszył.


## Aktualizacja: odzyskanie pakietu danych z Library — 2026-12-28

Przeszukano również Library i odnaleziono plik `TSI.part006` (153 922 279 B). Central directory zawiera 5611 wpisów, w tym dokładnie potrzebne materiały:

- `TSI/training/open-dialogue-2026-10-21/curated.json` — 38 452 B;
- `TSI/training/open-dialogue-2026-10-21/run-v2/candidate.pt` — 40 944 075 B;
- `TSI/training/open-dialogue-2026-10-21/run-v2/best.pt` — 40 921 572 B;
- `TSI/training/joint-rehearsal-2026-10-21/artifacts/model.pt` — 40 944 075 B;
- `TSI/training/joint-rehearsal-2026-10-21/artifacts/rollback.pt` — 40 606 463 B;
- `TSI/training/joint-rehearsal-2026-10-21/artifacts/last-optimizer.pt` — 637 079 B;
- `TSI/training/joint-rehearsal-2026-10-21/results/dataset.json` — 176 822 B.

To ważne: dane nie są nieobecne w materiałach użytkownika. Znajdują się w dużym, wieloczęściowym archiwum. Jednak w Library dostępny jest obecnie tylko plik `TSI.part006`; pozostałych części nie ma na liście plików. Sam fragment nie jest samodzielnym ZIP-em: central directory wskazuje pozycje w poprzednich woluminach, a próby odczytu tych wpisów kończą się błędem brakującego zakresu. SHA-256 dostępnego fragmentu: `fd97030c5f2b5d3a9242324644c5dbd1a061caa3cb329137dddb241503bf55c3`. Dla przykładu `curated.json` ma ujemny offset lokalnego nagłówka (-412 323 475 B), a `artifacts/model.pt` (-549 954 555 B), co potwierdza, że ich dane leżą poza dostępnym fragmentem. Nie da się więc jeszcze bezpiecznie wyodrębnić bajtów checkpointów ani danych.

Istotna korekta ścieżek: archiwum używa nazw `training/open-dialogue-2026-10-21` oraz `training/joint-rehearsal-2026-10-21/artifacts/model.pt`; nie używa ścieżek `tsi_native/open-dialogue-2026-10-21` i `joint-rehearsal-protected-v1/candidate.pt`, które zakłada skrypt rehearsal v2. Nie wolno po prostu przemianować `model.pt` na `candidate.pt` — trzeba odczytać checkpoint i sprawdzić jego format, klucze, wymiary oraz zgodność z `restore_joint` i skryptem treningowym.

Archiwum `TSI_1_4_oryginalne_zrodla_samonaprawy.zip` jest kompletne (19 wpisów), ale zawiera źródła .py i manifest SHA-256, nie checkpointy ani korpus open-dialogue. Pozostałe dostępne archiwa aplikacji zawierają inne eksperymenty (m.in. rehearsal capacity i pilot READ), nie zastępują powyższych wejść.

**Status:** odnaleziono właściwe dane i kandydackie checkpointy na poziomie indeksu archiwum; nie odczytano jeszcze ich zawartości. Trening nadal nie został uruchomiony, a aktywne wagi i `active_system.json` pozostają bez zmian. Następny wymagany element to pozostałe woluminy `TSI.part001`–`TSI.part005` (lub pełne, scalone archiwum TSI), aby można było zweryfikować i odtworzyć checkpointy.
