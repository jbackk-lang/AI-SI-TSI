# TSI 1.4 — analiza rodzin checkpointów po pełnym inwentarzu

Stan: 2026-12-29. Analiza statyczna raportów opublikowanych w repozytorium Belzi. Nie uruchamiano modeli, nie wykonywano treningu i nie zmieniano wag.

Źródła:
- `Belzi/docs/TSI_ALL_CHECKPOINTS_INVENTORY.json`
- `Belzi/docs/TSI_CHECKPOINT_METADATA_AUDIT.json`
- `Belzi/docs/TSI_ARCHIVE_CONTENT_AUDIT.md`
- `docs/TSI_CHECKPOINT_LOADER_COMPATIBILITY_AUDIT_2026-12-29.md`

## 1. Skala i integralność

| Wskaźnik | Wynik |
|---|---:|
| Znalezione pliki wag/checkpointów | 901 |
| Bezpiecznie odczytane pliki PyTorch | 900 |
| Pliki poza deserializacją PyTorch | 1 |
| Grupy identycznych SHA-256 | 57 |
| Pliki należące do grup duplikatów | 168 |
| Unikalne treści SHA-256 po deduplikacji logicznej | 790 |

Jeden plik `.safetensors` (497 793 896 B) został zahashowany, ale nie był deserializowany w tym audycie. Brak błędów bezpiecznego odczytu wśród 900 plików PyTorch nie dowodzi zgodności z loaderem ani poprawności działania.

## 2. Rozpoznane formaty

| Format | Liczba plików |
|---|---:|
| `tsi_causal_dialogue_readout_v1` | 51 |
| `tsi_full_text_h512_v1` | 13 |
| `tsi_rehearsed_joint_v1` | 5 |
| `tsi_joint_definition_core_v1` | 4 |
| `tsi_evidence_matrix_v1` | 8 |
| `tsi_matrix_core_v2` | 3 |
| `role_matrix_v1` | 3 |
| `tsi_dual_core_v1` | 2 |
| `tsi_question_matrix_position_v1` | 2 |
| Pozostałe rozpoznane formaty | 5 |
| Brak jawnego pola `format` | 805 |

Wśród 805 plików bez jawnego pola `format` jest 713 plików z drzewa `integrated_math`, 72 z `training`, 17 z `artifacts` i 3 z `backups`. Brak etykiety formatu nie oznacza automatycznie uszkodzenia: część plików to starsze lub wyspecjalizowane moduły, których rozpoznanie wymaga kodu konstrukcyjnego i manifestów.

Pozostałe rozpoznane formaty (poza tabelą główną): `tsi_ternary_readout_direct_v1` (1), `tsi_unified_h512_matrix_v1` (1), `tsi_dual_task_matrix_v3` (1), `tsi_matrix_consolidation_v1` (1) i `tsi_logic_operator_joint_v1` (1). Łącznie 14 nazw formatów.

## 3. Najważniejsze rodziny

### Causal dialogue readout — 51 plików

- Wszystkie 51 checkpointów mają 28 tensorów i 1 285 376 elementów tensorowych.
- Występują w eksperymencie `controlled-dialogue-2026-10-22` oraz w `training/web_learning_loop`.
- 47 wpisów znajduje się w katalogu snapshotów pętli uczenia.
- Inwentarz wskazuje 49 unikalnych SHA-256 dla 51 plików; dwa wpisy są więc dodatkowymi kopiami treści już obecnych w tej rodzinie.
- To nie są 51 niezależnych modeli. Wiele pozycji to wersje/snapshoty readoutu o tej samej architekturze.

Dwa checkpointy z eksperymentu controlled-dialogue mają w osobnym audycie metadanych potwierdzone `source_checkpoint_sha256` równe SHA-256 bazowego `joint-rehearsal` step 400. Nie wolno rozszerzać tego potwierdzenia na wszystkie 51 plików: dotychczasowy pełny inwentarz zawierał nazwy pól, ale nie ich wartości. Dlatego workflow został rozszerzony o bezpieczne zapisywanie wybranych pól provenance i fingerprintu tokenizera. Wynik tego ponownego audytu musi zostać sprawdzony przed uznaniem całej rodziny za zgodną.

### Full-text H512 — 13 plików z jawnym formatem

- 12 unikalnych SHA-256 wśród 13 wpisów.
- `tsi_full_text/model.pt` jest bajtowo identyczny z `training/full-text-memory-2026-10-21/full-text-v1/model.pt`.
- W tej samej rodzinie eksperymentów znajduje się także `full-text-v1/candidate.pt`, który nie ma jawnego pola `format`; nie przypisujemy mu loadera tylko na podstawie katalogu.
- Loader wymaga konstrukcji retained H512, zgodnego checkpointu rodzica, konfiguracji Generatora i tokenizera. Same tensory nie wystarczają.

### Joint rehearsal — 5 plików

- Trzy ścieżki (`joint-rehearsal/.../model.pt`, `solver-logic-students/.../rollback-source.pt`, `web_learning_loop/base.pt`) mają ten sam SHA-256: `f338994f...`.
- `open-dialogue/.../best.pt` i `candidate.pt` mają różne SHA-256. Wspólny format i kształty tensorów nie czynią ich tym samym modelem.
- Zgodnie z wcześniejszym audytem loadera format ma ścieżkę odtworzenia przez `joint_core.restore_joint` i `rehearsed_joint.restore_rehearsed`; wymaga jednak zgodnego kompletu modułów.

### Joint definition core — 4 pliki

- `joint-rehearsal/.../rollback.pt` jest identyczny z `joint-core/.../joint.pt`.
- Dwa pozostałe pliki mają inne SHA-256 i nie mogą być uznane za kopie tej samej wagi.
- Format ma ścieżkę loadera, ale wymaga zachowania zgodnej konstrukcji bazowej.

### Evidence i matrix

- `tsi_evidence_matrix_v1`: 8 ścieżek, dwie różne treści SHA-256; większość wpisów to kopie w backupach i kolejnych eksperymentach.
- `tsi_matrix_core_v2`: 3 ścieżki, jeden wspólny SHA-256.
- `role_matrix_v1`: 3 ścieżki, jeden wspólny SHA-256.
- Nie należy liczyć kopii zapasowych jako niezależnych modeli ani wybierać wersji na podstawie samego czasu modyfikacji.

## 4. Tokenizery i rodzice modeli

Spis archiwum wykazuje osiem plików `tokenizer.json` o rozmiarze 126 318 B w rodzinach native-language, native-source-dialogue, native-joint-source i full-text-memory. Sam identyczny rozmiar nie dowodzi identycznej zawartości. Osiem plików wymaga porównania SHA-256 i powiązania z checkpointami.

Dodatkowo `integrated_math/code/manager/polish_encoder_safe` zawiera osobny model `.safetensors` oraz pliki `tokenizer.json`, `tokenizer_config.json`, `vocab.json` i `merges.txt`. To odrębna rodzina artefaktów; nie należy jej utożsamiać z tokenizerem H512.

## 5. Dane, logi i prywatność — blokada publikacji surowych zasobów

Spis archiwum obejmuje:
- 23 pliki JSONL, w tym 21 małych `task_journal.jsonl` w runtime, `training/offline-dictionary-reader-2026-10-21/tsi-led-conversation.jsonl` i `training/web_learning_loop/learning.log.jsonl`;
- 16 plików SQLite oraz dodatkowe pliki sidecar SQLite;
- liczne datasety, curricula, odpowiedzi, raporty i pliki `sources/*.json` w eksperymentach treningowych;
- runtime stores, m.in. `runtime/memory.sqlite`, `runtime/memory_incubator.sqlite`, `runtime/lexicon.sqlite`, `runtime/imported-knowledge.sqlite` i bazy w `data/`.

Te pliki mogą zawierać rozmowy, treści użytkowników, historię pracy, pamięć, dane źródłowe lub informacje pochodzące z zewnętrznych dokumentów. Nie są zatwierdzone do publicznego repozytorium. Przed jakąkolwiek publikacją potrzebne są: inspekcja struktury bez ujawniania treści, klasyfikacja źródła i zgód/licencji, wykrywanie danych osobowych/sekretów oraz decyzja, czy publikować tylko syntetyczne metadane, czy nic.

## 6. Decyzje

1. Nie wybierać jeszcze jednego „najlepszego” checkpointu. Inwentarz rozstrzyga integralność plików i duplikaty, nie jakość odpowiedzi.
2. Nie scalać 51 readoutów do jednej wersji ani nie łączyć ich z bazą bez walidacji hashów źródłowych.
3. Nie traktować 805 plików bez `format` jako błędnych; najpierw powiązać je z kodem, manifestami i eksperymentami.
4. Nie publikować surowych baz, logów, rozmów ani datasetów przed osobnym audytem prywatności i licencji.
5. Nie uruchamiać treningu, nie promować wag i nie zmieniać aktywnego modelu na podstawie samego inwentarza.

## 7. Następny etap

- Zweryfikować nowy raport z polami provenance i fingerprintami tokenizerów.
- Porównać SHA-256 wszystkich ośmiu tokenizerów H512 oraz ustalić, które checkpointy je osadzają.
- Zbudować mapę rodzic → eksperyment → checkpoint → loader dla rodzin joint, full-text i causal readout.
- Osobno sklasyfikować dane treningowe, holdouty, raporty, logi i bazy runtime; dopiero potem zdecydować o zakresie publikacji.
