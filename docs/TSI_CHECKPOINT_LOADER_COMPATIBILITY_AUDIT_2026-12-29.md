# TSI 1.4 — audyt zgodności checkpointów z loaderami

Stan: 2026-12-29. Audyt statyczny odzyskanego kodu źródłowego i ścieżek odtwarzania. Nie uruchamiano checkpointów, nie wykonywano treningu i nie zmieniano wag.

## Zakres

Powiązano formaty checkpointów z funkcjami odtwarzającymi w odzyskanym snapshotcie `recovered/tsi14_source_snapshot/`. To potwierdza istnienie ścieżki loadera w kodzie, ale samo w sobie nie dowodzi zgodności konkretnego pliku wag z konkretnym commitem, kompletności zależności ani poprawności działania w runtime.

## Mapa format → loader

| Format checkpointu | Kod odtwarzający | Wymagania / ograniczenia |
|---|---|---|
| `tsi_rehearsed_joint_v1` | `TSI/training/joint-rehearsal-2026-10-21/code/load_model.py` → `joint_core.restore_joint` → `rehearsed_joint.restore_rehearsed` | Loader wymaga modułów z katalogu eksperymentu: `joint_core.py`, `rehearsed_joint.py`, `definition_matrix_dual.py` i ich zależności. `restore_rehearsed` usuwa prefiks `definition_readout.` do rekonstrukcji bazowego modelu, instaluje chroniony readout i ładuje pełny state dict z `strict=True`. |
| `tsi_joint_definition_core_v1` | `joint_core.restore_joint` → `definition_matrix_dual.restore_definition_matrix` | Loader akceptuje także `tsi_definition_matrix_dual_v1`. Konstrukcja bazuje na wcześniejszych klasach dual/question/source; wymaga zgodnych modułów i konstrukcji bazowej. |
| `tsi_full_text_h512_v1` | `TSI/artifacts/truth_readout/code/full_text_source.py::restore_full_text` | Wymaga `native_generator.Generator`, `tsi_shared.unified.restore`, `retained_construction`, `tokenizer_json`, pełnego state dict oraz zgodnych zależności retained H512. Nie jest samodzielnym plikiem wag bez konstrukcji i tokenizera. |
| `tsi_ternary_readout_direct_v1` | `ternary_readout_decoder.restore_readout` → `ternary_memory_decoder.restore_ternary` → `research_model_runtime._restore_raw` | To rozszerzony checkpoint generatora direct-decoder, a nie samodzielny językowy model. Loader usuwa warstwy statusu do odtworzenia rodzica, następnie ładuje rozszerzony decoder z `strict=True`. Potrzebuje `encoder_checkpoint`, manifestu ochrony logiki, konfiguracji generatora i tokenizera. Audyt metadanych wykazał `deployed: false`. |
| `tsi_causal_dialogue_readout_v1` | Brak kompletnej, dedykowanej funkcji restore w odzyskanym katalogu eksperymentu. Konstrukcja treningowa: `train_dialogue_readout.py` + `dialogue_readout.py::DialogueReadout`. | Checkpoint przechowuje tylko readout weights, width, vocab, hash checkpointu źródłowego i step. Do odtworzenia potrzebny jest dokładny bazowy checkpoint joint-rehearsal, zgodny model bazowy i jawne sprawdzenie `source_checkpoint_sha256`. Nie znaleziono kompletnego, produkcyjnego loadera łączącego te elementy. |

## Ustalenia szczegółowe

### 1. Joint rehearsal — 400 kroków

`joint_core.restore_joint` deleguje format `tsi_rehearsed_joint_v1` do `restore_rehearsed`. Funkcja tworzy kopię checkpointu w formacie bazowym `tsi_joint_definition_core_v1`, usuwa dodatkowe klucze readoutu definicji, odtwarza bazę przez `restore_joint`, instaluje chroniony readout i ładuje oryginalny state dict z `strict=True`.

Wniosek: ścieżka rekonstrukcji jest jawna i sprawdza zgodność nazw/kształtów wag przez strict load. Nie potwierdza jednak jeszcze, że wybrany plik `model.pt` jest dokładnie tym checkpointem, na którym trenowano późniejszy dialogue readout.

### 2. Joint definition core — rollback / wariant bazowy

`restore_joint` przyjmuje `tsi_joint_definition_core_v1`, normalizuje format do `tsi_definition_matrix_dual_v1` i przekazuje go do `restore_definition_matrix`. Loader korzysta z wcześniejszego `QuestionMatrixDual` i zachowuje ustawienia `joint_gradients` oraz `coupling_enabled`.

Wniosek: format ma ścieżkę odtworzenia, ale pełna zgodność wymaga zachowania wersji całego łańcucha modułów, nie tylko `joint_core.py`.

### 3. Full-text H512

`restore_full_text` odtwarza retained model przez `tsi_shared.unified.restore`, buduje `Generator(**config)`, tworzy `FullTextSource` z tokenizera i wykonuje `load_state_dict(..., strict=True)`.

Wniosek: sama obecność 173 tensorów i formatu `tsi_full_text_h512_v1` nie wystarcza do uruchomienia. Kluczowe są `retained_construction`, pełne wagi retained H512, konfiguracja Generatora i oryginalny tokenizer.

### 4. Ternary readout

`restore_readout` najpierw sprawdza format, buduje checkpoint rodzica `tsi_ternary_memory_direct_v1`, usuwa wagi nowych warstw statusu z wag rodzica, a następnie używa `restore_ternary`. Ta funkcja przekształca rodzica do `tsi_end_to_end_direct_v1` i deleguje do `research_model_runtime._restore_raw`.

Wniosek: nie wolno traktować tego pliku jako zamiennego checkpointu dla głównego H512/joint modelu. Jest to osobna ścieżka generatora direct-decoder, zależna od checkpointu enkodera i ochrony logiki.

### 5. Causal dialogue readout

Skrypt treningowy zamraża parametry bazowego modelu joint-rehearsal, tworzy `DialogueReadout(width, vocab, model.cores[1].base.output.weight)` i zapisuje osobny checkpoint readoutu. W zapisanych metadanych jest hash bazowego checkpointu, ale nie ma wag modelu bazowego.

Wniosek: brak dedykowanego, zweryfikowanego loadera oznacza blokadę wdrożenia. Przed ewentualnym odtworzeniem należy sprawdzić hash źródłowego checkpointu, odtworzyć bazę z dokładnie tego pliku, zbudować readout z zapisanych wymiarów i wykonać `load_state_dict(strict=True)`. Nie należy zgadywać bazowego pliku na podstawie podobnego formatu lub kształtów tensorów.

## Powiązania potwierdzone hashami źródłowymi

Pełny JSON metadanych z Belzi pozwala potwierdzić dwa konkretne połączenia:

- `training/controlled-dialogue-2026-10-22/causal-readout-v1/candidate.pt` oraz `controlled-readout-v2/candidate.pt` zapisują `source_checkpoint_sha256 = f338994f474d19113f19ca9a8027e50ff2e20240aa83d3b9546cb0042b465b66`.
- `artifacts/truth_readout/candidate.pt` zapisuje ten sam `source_checkpoint_sha256` i `parent_encoder_sha256`.
- Hash ten jest równy SHA-256 `training/joint-rehearsal-2026-10-21/artifacts/model.pt` (format `tsi_rehearsed_joint_v1`, step 400).

To jest mocne, bezpośrednie powiązanie provenance: oba causal readouty i truth-readout wskazują dokładnie na checkpoint joint-rehearsal step 400, a nie tylko na zgodne wymiary tensorów. Nadal nie dowodzi to jakości ani generalizacji tych rozszerzeń.

Dodatkowe ostrzeżenia:

- `training/full-text-memory-2026-10-21/full-text-v1/candidate.pt` nie ma w audycie pola `format`, mimo że zawiera 173 tensory. Nie przypisujemy mu automatycznie loadera `tsi_full_text_h512_v1`; wymaga osobnego sprawdzenia struktury i metadanych.
- `training/open-dialogue-2026-10-21/run-v2/best.pt` i `candidate.pt` mają format `tsi_rehearsed_joint_v1`, ale różne SHA-256. Oba mają 375 tensorów; wspólny format i liczba tensorów nie czynią ich tym samym modelem ani nie rozstrzygają oceny eksperymentu.
- `training/joint-core-2026-10-21/artifacts/joint.pt` jest bajtowo identyczny z `training/joint-rehearsal-2026-10-21/artifacts/rollback.pt` (ten sam SHA-256 `6360f8a9…`). Nie liczyć ich jako niezależnych wariantów.

## Decyzje bezpieczeństwa

- Żaden checkpoint nie został uruchomiony ani załadowany w tym audycie.
- Nie wykonano treningu, zapisu ani podmiany wag.
- Nie zmieniono modelu aktywnego.
- `deployed: false` pozostaje ważnym sygnałem dla kandydatów truth-readout i dialogue-readout.
- Zgodność loadera nie jest równoznaczna z jakością odpowiedzi, generalizacją ani gotowością do wdrożenia.

## Następne wymagane kontrole

1. Dla wszystkich checkpointów z archiwum utworzyć inwentarz: ścieżka, rozmiar, SHA-256, format, krok, tensor count, tensor shapes, powiązany loader i wymagane pliki konstrukcyjne.
2. Dla każdego formatu potwierdzić dokładny checkpoint bazowy oraz hash źródłowy tam, gdzie jest zapisany.
3. Zidentyfikować duplikaty SHA-256 oraz grupy wag o takich samych kształtach, ale różnych hashach.
4. Sprawdzić zależności tokenizerów, konstrukcji H512 i manifestów ochrony logiki.
5. Dopiero po audycie danych i kodu przygotować osobne testy odtworzenia w izolowanym środowisku. Nie wykonywać treningu ani promocji wag na tym etapie.
