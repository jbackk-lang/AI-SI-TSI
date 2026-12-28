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
