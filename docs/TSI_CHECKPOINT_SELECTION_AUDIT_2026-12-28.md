# TSI 1.4 — audyt wybranych checkpointów

Stan: 2026-12-28. To audyt metadanych, nie test jakości ani zgoda na wdrożenie.

## Metoda i zakres

- Wybrano 12 checkpointów z kluczowych eksperymentów TSI.
- Wszystkie 12 załadowano przez PyTorch 2.6.0 CPU z jawnym `weights_only=True`.
- Nie użyto niebezpiecznego fallbacku pickle.
- Zebrano format, krok, liczbę tensorów i liczbę elementów tensorów.
- Nie wykonano treningu, zapisu checkpointów, podmiany wag ani wdrożenia.
- Nie audytowano w ten sposób pozostałych 888 checkpointów.

Szczegółowy raport źródłowy: [Belzi — TSI_CHECKPOINT_METADATA_AUDIT.md](https://github.com/jbackk-lang/Belzi/blob/main/docs/TSI_CHECKPOINT_METADATA_AUDIT.md) oraz plik JSON obok.

## Najważniejsze wyniki

| Checkpoint | Format / krok | Tensory / elementy | SHA-256 — skrót |
|---|---|---:|---|
| `artifacts/truth_readout/candidate.pt` | `tsi_ternary_readout_direct_v1`, selected step 80 | 626 / 24 662 941 | `f07c066d…` |
| `training/joint-rehearsal…/model.pt` | `tsi_rehearsed_joint_v1`, step 400 | 375 / 10 966 545 | `f338994f…` |
| `training/joint-rehearsal…/rollback.pt` | `tsi_joint_definition_core_v1`, step 60 | 367 / 10 888 334 | `6360f8a9…` |
| `training/joint-rehearsal…/last-optimizer.pt` | optimizer, step 400 | 24 / 156 430 | `89a77f1b…` |
| `training/open-dialogue…/best.pt` | `tsi_rehearsed_joint_v1`, step 40 | 375 / 10 966 545 | `ac9aac28…` |
| `training/open-dialogue…/candidate.pt` | `tsi_rehearsed_joint_v1`, step 40 | 375 / 10 966 545 | `0cd1f393…` |
| `training/full-text-memory…/model.pt` | `tsi_full_text_h512_v1`, step 75 | 173 / 5 367 703 | `06fe3f89…` |
| `training/controlled-dialogue…/candidate.pt` | `tsi_causal_dialogue_readout_v1`, step 100 | 28 / 1 285 376 | `6d10568a…` / `f18f6803…` |

## Wnioski istotne dla wyboru

1. **Truth readout:** kandydat ma 24,66 mln elementów tensorów. Metadane mówią o 48 chronionych odpowiedziach, 0 utraconych w tej próbie i 14,85 mln parametrów uczonych w etapie naprawczym. Jednocześnie pole `deployed` ma wartość `false`. Nie jest to aktywny model.
2. **Joint rehearsal:** `model.pt` to wariant po 400 krokach. `rollback.pt` to wcześniejszy wariant z kroku 60. `last-optimizer.pt` pochodzi z kroku 400; README zaznacza, że sam nie jest punktem wznowienia chronionej wersji.
3. **Duplikat:** `training/joint-core-2026-10-21/artifacts/joint.pt` ma identyczny SHA-256 jak `joint-rehearsal/.../rollback.pt`. To ten sam plik checkpointu, nie drugi niezależny model.
4. **Open dialogue:** `best.pt` i `candidate.pt` mają ten sam format, krok i kształty tensorów, ale różne SHA-256. Raport eksperymentu odrzuca ten wariant z powodu pogorszenia definicji i braku poprawnych nowych rozmów w ręcznej ocenie.
5. **Full-text memory:** model z kroku 75 jest oznaczony jako `tsi_full_text_h512_v1`; raport eksperymentu stwierdza, że kandydat nie poprawił jakości odpowiedzi i nie zastąpił aktywnego modelu.
6. **Controlled dialogue:** dwa checkpointy readoutu z kroku 100 mają po 1,285,376 elementów tensorów. Wynik 4/4 dotyczył ćwiczonych przykładów; dokumentacja wyraźnie nie uznaje go za dowód generalizacji.

## Decyzja operacyjna

Na tym etapie nie promować żadnego z tych checkpointów. Najpierw należy powiązać każdy format z dokładną wersją kodu, odtworzyć zależności i przeprowadzić testy na nowych rodzinach danych oraz testy regresji. Wszystkie wagi pozostają archiwalne i nietknięte.
