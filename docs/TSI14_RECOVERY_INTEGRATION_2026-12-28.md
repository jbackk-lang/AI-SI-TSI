# TSI 1.4 — odzyskany kod i kontrolowana integracja

Stan: 2026-12-28. Branch: `recovery/tsi14-source-snapshot-2026-12-28`.

## Co odzyskano

- Źródłowe archiwum sześciowoluminowe przeszło kontrolę SHA-256, test 7-Zip i rozpakowanie.
- W pełnym archiwum: 4 844 pliki, 3 919 940 524 B danych rozpakowanych.
- Do tego repozytorium przeniesiono wyselekcjonowany snapshot kodu, dokumentacji, konfiguracji i informacji licencyjnych: 630 plików, ok. 2,95 MB.
- Snapshot: `recovered/tsi14_source_snapshot/`; manifest z rozmiarami i SHA-256: `SOURCE_MANIFEST.json`.
- Nie przenoszono zbiorów rozmów, datasetów treningowych, checkpointów, optimizerów, baz runtime, logów ani binarnych zależności.

## Walidacja

- 593 pliki Python przeszły parsowanie AST.
- 37 testów wspólnego modułu matrycowego przeszło w `TSI_lokalna/app`.
- Te same 37 testów przeszły w `TSI_lokalna/tsi_general`.
- Testy wykonano bez treningu i bez wczytywania checkpointów.
- Porównanie nazw i SHA-256: 295 odzyskanych modułów ma dokładne odpowiedniki w istniejącym repozytorium, 243 ma kandydatów o tej samej nazwie, lecz inną treść, a 55 nie ma odpowiednika o tej samej nazwie. Porównanie opiera się na identyfikatorach Git blob, więc nie myli różnic końców linii z różnicami treści. To klasyfikacja wstępna; podobna nazwa nie oznacza zgodności funkcjonalnej.

## Przywrócony brakujący moduł

Oryginalny `tsi_shared/__init__.py` w obu pakietach już importował `MatrixCore` z `.core`, ale pliku `core.py` brakowało. Przywrócono moduł w dwóch miejscach:

- `TSI_lokalna/app/tsi_shared/core.py`
- `TSI_lokalna/tsi_general/tsi_shared/core.py`

Źródło: `TSI/tsi_shared/core.py` z odzyskanego archiwum, wersja 0.6.0. Obie kopie przechodzą 37 testów.

W obu `local_tools.py` dodano warunek rejestracji adaptera sygnałowego: musi istnieć zarówno `signal_analysis.py`, jak i `artifacts/signal_analysis/active.json`. Sama obecność kodu nie oznacza aktywnego, zakwalifikowanego modelu. W obecnym checkout brak aktywnego pliku modelu, więc adapter sygnałowy nie jest reklamowany jako dostępny. Nie podmieniano modelu ani konfiguracji.

## Ważne rozróżnienie wersji

- `TSI/artifacts/truth_readout/code/joint_core.py` jest bajtowo identyczny z obecnym `TSI_lokalna/tsi_native/joint_core.py`.
- Obecny `joint_core.py` ma też dokładne odpowiedniki w `training/solver-logic-students-2026-10-21` oraz `training/web_learning_loop`.
- Wersje z `training/joint-core-2026-10-21` i `training/joint-rehearsal-2026-10-21` różnią się od bieżącego modułu; pozostają osobnymi wariantami wymagającymi analizy checkpointów i zależności.

## Wyniki treningów — nie są zgodą na wdrożenie

Odzyskane raporty wskazują m.in.:

- Joint rehearsal: 49/85 → 53/85 na historycznych zestawach; raport nie dowodzi generalizacji na swobodną rozmowę.
- Open dialogue: kandydat odrzucony; raport opisuje pogorszenie definicji i brak poprawnych nowych rozmów w ręcznej ocenie.
- Full-text memory: nowy kandydat nie poprawił jakości odpowiedzi i nie zastąpił aktywnego modelu.

Te checkpointy pozostają materiałem archiwalnym. Nie uruchomiono treningu, nie zmieniono aktywnych wag i nie wykonano wdrożenia.

## Licencje i konfiguracja

- Snapshot zawiera `SOURCE_LICENSE`, `SOURCE_README.md` oraz odnalezione pliki licencyjne i notice.
- Nie skopiowano samych danych OpenAssistant ani datasetów zawierających treść rozmów.
- Historyczny `TSI/tsi_modules.json` wskazuje ścieżki do zewnętrznych repozytoriów i katalogów sąsiednich. Nie należy go aktywować jako bieżącej konfiguracji bez osobnego odtworzenia tych zależności.
- Skan wzorców sekretów w tekstowych plikach archiwum nie wykazał dopasowań, ale nie jest to pełna gwarancja bezpieczeństwa. Przed publikacją całego snapshotu nadal potrzebny jest audyt licencji, prywatności i zależności.

## Status

To jest zachowawczy import źródłowy i naprawa brakującego modułu, nie integracja wszystkich eksperymentalnych wariantów. Snapshot zachowuje pochodzenie; aktywne moduły zmieniono tylko tam, gdzie brakowało importowanego `core.py` i gdzie adapter sygnałowy był błędnie rejestrowany bez metadanych aktywnego modelu.
