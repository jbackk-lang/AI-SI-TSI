# TSI 1.4 — dopasowanie checkpointów do protokołów i decyzji (2026-12-29)

## Źródła

Raport zestawia:
- `Belzi/docs/TSI_ALL_CHECKPOINTS_INVENTORY.md` i `TSI_CHECKPOINT_METADATA_AUDIT.md`;
- `Belzi/docs/TSI_CHECKPOINT_METADATA_AUDIT.json`;
- odzyskane skrypty i raporty w `AI-SI-TSI/recovered/tsi14_source_snapshot/TSI/training/`.

SHA-256 podano jako hash pliku z archiwum, a nie Git blob SHA.

## Potwierdzone połączenia

### Joint rehearsal → Open Dialogue run-v2

- Bazowy checkpoint Joint Rehearsal:
  - ścieżka: `training/joint-rehearsal-2026-10-21/artifacts/model.pt`
  - rozmiar: 40,944,075 B
  - SHA-256: `f338994f474d19113f19ca9a8027e50ff2e20240aa83d3b9546cb0042b465b66`
  - format: `tsi_rehearsed_joint_v1`, step 400.
- Open Dialogue run-v2:
  - `run-v2/best.pt`: 40,921,572 B, SHA-256 `ac9aac28aed5dede1f35123427bf1cd3576e63e607c9945ec9aef9f2ab7a4d68`;
  - `run-v2/candidate.pt`: 40,944,075 B, SHA-256 `0cd1f393484b88efbd0ffd0702477328ef6a426ca1f6f819bc88b6c3c650f608`.
- Audyt metadanych potwierdza, że oba warianty Open Dialogue zapisują `source_checkpoint_sha256` równe hashowi bazowego Joint Rehearsal. To potwierdza pochodzenie od konkretnego checkpointu, nie jakość wyniku.
- Kandydat Open Dialogue jest odrzucony według zachowanego `RESULT.md`: definicje 6/16 zamiast 16/16, nowe rozmowy 0/8 ręcznie ocenionych jako spójne i zgodne z pytaniem. Nie wdrażać.

### Joint core rollback → Joint rehearsal rollback

- `training/joint-core-2026-10-21/artifacts/joint.pt` i `training/joint-rehearsal-2026-10-21/artifacts/rollback.pt` mają identyczny SHA-256:
  `6360f8a99672e5b23fa0611698662da7392daf7c48670b1c813cc507e1c14ef3`.
- Jest to potwierdzona kopia bajt w bajt checkpointu bazowego/rollback, nie osobny wytrenowany wariant.

### Controlled Dialogue readout → Joint rehearsal base

- Dwa checkpointy readoutu:
  - `causal-readout-v1/candidate.pt`: SHA-256 `6d10568afc6b353f0a240720d494f514a365f8d1ddcb2650af00c86bc4de465f`;
  - `controlled-readout-v2/candidate.pt`: SHA-256 `f18f680347df6717964dfe17d2cbc1f3ad1a9f2c6766bc36a78ef820c80515f4`.
- Oba mają metadane `source_checkpoint_sha256` równe `f338994f...`, czyli dokładnie Joint Rehearsal step 400.
- To dwa różne readouty na tym samym bazowym modelu. Żaden nie oznacza, że wagi rdzeni zostały ponownie wytrenowane.

## Full-text memory — rozdzielić dwa pliki

- `full-text-v1/candidate.pt`: 19,957,579 B, SHA-256 `e7d518b0005c48db7a55f636de84c2a55cd6f3626e0f2d26cfc223d27acca43d`, metadane bez pola `format`, step 75.
- `full-text-v1/model.pt`: 20,031,875 B, SHA-256 `06fe3f89af12043e3111584fc848ddc89d6fc35f9d31a0c2ac64f4be774681fb`, format `tsi_full_text_h512_v1`, step 75.
- Nie są to identyczne pliki. WYNIKI.md opisuje kandydata z kroku 75 jako niewdrożony i jakościowo nielepszy od poprzedniego generatora. Nie wolno używać samego podobieństwa liczby tensorów lub kroku do utożsamienia tych plików.
- Skrypt treningowy jawnie ładuje dodatkowo generator `native-source-dialogue`, retained `shared_evidence/model.pt`, wcześniejszy `joint-v1/candidate.pt`, lokalny tokenizer i curriculum. Raport zapisuje SHA256 dwóch pierwszych zależności. Bez pełnych plików wejściowych i raportu danego przebiegu nie ma kompletnej reprodukcji.

## Najważniejsza luka: Joint Rehearsal data + tokenizer

Kod treningowy Joint Rehearsal odczytuje:
- `definition-training-v1/dataset.json`;
- `dual-correction-curriculum-v1/dataset.json`;
- `dual-core-v1/dataset.json`;
- generuje lokalnie 96 przykładów train oraz 24 dev i 24 test;
- ładuje `joint-core-training-v1/joint.pt`, którego SHA-256 jest potwierdzony jako `6360f8a9...`;
- korzysta z tokenizera pobranego z obiektu modelu (`model._tokenizer`), a nie z osobnego, jawnie hashowanego pliku w tym skrypcie.

W inwentarzu checkpointów i audycie danych nie ma jeszcze kompletnego, jawnego powiązania SHA-256 dla wszystkich trzech datasetów i tokenizera z tym konkretnym przebiegiem. Sam `results/dataset.json` w archiwum nie zastępuje źródłowych splitów i konfiguracji wejściowej. W konsekwencji: checkpoint i jego bezpieczne odczytanie są potwierdzone, ale pełna reprodukowalność treningu nie jest.

## Decyzja audytowa

| Rodzina | Pochodzenie | Wynik / status | Decyzja |
|---|---|---|---|
| Joint rehearsal step 400 | Hash i rollback potwierdzone; pełny hash dataset/tokenizer jeszcze nie | ograniczony dodatni wynik 53/85 historycznych zadań, bez utraty wcześniejszych poprawnych odpowiedzi w badanych grupach | zachować jako główny kandydat badawczy; nie wdrażać automatycznie |
| Open Dialogue run-v2 | source hash potwierdza Joint rehearsal step 400 | kandydat odrzucony z powodu regresji definicji i 0/8 nowych rozmów | odrzucony |
| Controlled Dialogue readouts | source hash potwierdza Joint rehearsal step 400 | 4/4 na ćwiczonych przykładach, brak dowodu generalizacji | zachować jako eksperyment |
| Full-text memory | osobne zależności; model i candidate mają różne hashe | brak poprawy odpowiedzi, pogorszenie „brak informacji” | odrzucony jako zamiennik produkcyjny |

Nie uruchomiono treningu, nie zmieniono wag ani nie wdrożono checkpointu. Wszystkie oryginalne warianty należy zachować.
