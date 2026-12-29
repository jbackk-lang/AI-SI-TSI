# TSI 1.4 — lineage treningu joint-core → joint-rehearsal (2026-12-29)

## Zakres i metoda

To jest audyt statyczny skryptów źródłowych oraz README odzyskanego snapshotu TSI 1.4. Nie uruchamiano treningu, nie odtwarzano checkpointów, nie zmieniano wag i nie wdrażano żadnego modelu. Pliki datasetów nie należą do wyselekcjonowanego source exportu 630 plików; ich treść i hashe trzeba potwierdzić osobno na pełnym odzyskanym archiwum.

## Łańcuch potwierdzony na poziomie kodu

### 1. Joint core — punkt startowy dla dwóch rdzeni

Skrypt: `training/joint-core-2026-10-21/code/train_joint_core.py`.

- Inicjalizacja z `definition-training-v1/candidate.pt`.
- Dane treningowe: `definition-training-v1/dataset.json`, `dual-correction-curriculum-v1/dataset.json`; skrypt łączy definicje, przykłady faktograficzne `dialogue_grounded` i retention.
- Dane doboru: definicyjne dev + faktograficzne dev.
- 60 minibatchy, seed 2026102188; wariant joint i single dostają te same partie, początkowy stan i tempo uczenia.
- Wariant joint przepuszcza gradient przez oba rdzenie i obie pamięci H512; kontrolny single zamraża pierwszy rdzeń.
- Wybór checkpointu jest oparty na dev. Testy są raportowane dopiero po wyborze; starszy zestaw językowy jest jednak jawnie powtórkowy i występował w treningu.
- README podaje remis na doborze 23/24 oraz identyczne wyniki w kilku grupach. Na historycznym previous_error_test oba warianty mają 6/8 wobec wcześniejszego 8/8. Joint nie wykazał więc przewagi jakościowej; został wybrany jako kierunek architektoniczny, nie jako dowiedziony lepszy model.

### 2. Korekta odpowiedzi opartej na źródłach — etap pośredni

Skrypt: `training/joint-rehearsal-2026-10-21/code/train_error_corrector.py`.

- Inicjalizuje się z `dual-core-v1/dual.pt`, nie z joint-core checkpointu.
- Zachowuje pierwszy rdzeń i router; trenuje wybrane parametry drugiego rdzenia.
- Błędne szkice są wydobywane wyłącznie z `dual-core-v1/dataset.json` train_base; testy nie są używane do gradientów.
- Tworzy nowe przykłady dev/test i dołącza szkic pierwszego rdzenia do promptu jako jawny błędny draft.
- Raportuje hash źródłowego checkpointu i sprawdza niezmienność pierwszego rdzenia, routera oraz pliku źródłowego.
- Ten etap jest częścią pochodzenia danych używanych później przez rehearsal, ale jego candidate nie jest bazowym checkpointem joint-rehearsal.

### 3. Joint rehearsal — właściwy model bazowy dla 51 readoutów dialogowych

Skrypt: `training/joint-rehearsal-2026-10-21/code/train_joint_rehearsal.py`.

- Inicjalizuje się z `joint-core-training-v1/joint.pt` i wywołuje `restore_joint`.
- Dane faktograficzne: `dual-correction-curriculum-v1/dataset.json` (tylko rekordy train typu `dialogue_grounded`) plus 96 wygenerowanych przykładów faktograficznych.
- Dane definicyjne: `definition-training-v1/dataset.json` train.
- Dodatkowe świeże dev/test są generowane oddzielnie. Skrypt asertywnie sprawdza, że prompty treningowe nie przecinają się z promptami świeżego dev/test, wcześniejszym testem faktów i testem starego rdzenia.
- 400 kroków. Każda partia zawiera 3 fakty i 1 definicję. Hint jest wprowadzany tylko do reprezentacji drugiego rdzenia: co drugi krok w pierwszych 100, co czwarty w kolejnych 100, bez hintu w ostatnich 200.
- Trening dotyczy macierzy query/key/gate drugiego rdzenia i macierzy pozycji; parametry pozostałych sieci są zamrożone. W kodzie jest jawna kontrola, że niezmieniane tensory pozostają identyczne.
- Dobór odbywa się na świeżym dev NLL przy ograniczeniu regresji definicji. Testy są wykonywane po treningu i bez hintu.
- README raportuje 49/85 → 53/85 na zestawach historycznych, bez utraty wcześniej poprawnych odpowiedzi w tych zestawach; świeże fakty 23/24 → 24/24; nowe definicje 16/16. To ograniczone zadania źródłowe, nie dowód swobodnej rozmowy.
- Checkpoint z tego eksperymentu ma format `tsi_rehearsed_joint_v1`. Audyt metadanych wykazał hash `f338994f474d19113f19ca9a8027e50ff2e20240aa83d3b9546cb0042b465b66` dla `joint-rehearsal-2026-10-21/artifacts/model.pt` (step 400).

### 4. Controlled dialogue — dołączony readout, nie nowy wspólny rdzeń

README: `training/controlled-dialogue-2026-10-22/README.md`.

- Dwa bloki causal transformer i słownikowy readout (1,285,376 parametrów) są dodane do wspólnej reprezentacji dwóch zachowanych rdzeni.
- Sterownik robi krótkie serie i rollback wag oraz stanu Adam przy pogorszeniu; README opisuje 4/4 na czterech ćwiczonych przykładach.
- Sam README zastrzega, że jest to przyswojenie przykładów treningowych, nie dowód generalizacji.
- Inwentarz checkpointów wskazuje 51 plików `tsi_causal_dialogue_readout_v1`; wszystkie 51 mają `source_checkpoint_sha256` równe hashowi joint-rehearsal step 400. To potwierdza wspólną bazę pochodzenia, nie jakość każdego wariantu. 49 różnych hashy plików oznacza wiele odmiennych readoutów na tym samym base.

## Ważne rozdzielenie rodzin

- `joint-core-2026-10-21` startuje od definitional candidate.
- `train_error_corrector.py` startuje od `dual-core-v1/dual.pt`.
- `train_joint_rehearsal.py` startuje od `joint-core-training-v1/joint.pt`.
- `controlled-dialogue` readouty wskazują hash checkpointu joint-rehearsal step 400.
- Nie wolno scalać tych gałęzi po podobnych nazwach. To różne inicjalizacje i różne cele treningowe.
- `tsi_full_text_h512_v1` jest odrębną rodziną: jej loader odtwarza retained model, Generator, tokenizer i konstrukcję H512. Nie należy przypisywać jej automatycznie do powyższego łańcucha joint-rehearsal.

## Co nadal trzeba potwierdzić na pełnym archiwum

1. Hash i dokładna zawartość wszystkich wejściowych datasetów: `definition-training-v1/dataset.json`, `dual-correction-curriculum-v1/dataset.json`, `dual-core-v1/dataset.json`, oraz plików źródłowych `joint-core-training-v1/joint.pt`.
2. Hash bajtów tokenizerów JSON oraz dowód, który konkretny tokenizer został osadzony w każdym checkpointcie. Sama zgodność rozmiaru/fingerprintu nie dowodzi identyczności wszystkich danych.
3. Pełne konfiguracje i historię runów: seed, optimizer, wybrany krok, checkpoint bazowy i hash wynikowego checkpointu.
4. Semantyczny overlap promptów/odpowiedzi między różnymi eksperymentami; ID overlap audit nie rozstrzyga podobieństwa treści.
5. Odtworzenie loadera i dokładne porównanie inferencji po round-trip dla każdego kandydata, w odizolowanym środowisku.

## Decyzja audytowa

Na obecnym materiale można odtworzyć część łańcucha pochodzenia i rozdzielić rodziny modeli. Nie ma jeszcze wystarczających dowodów, by wskazać jeden checkpoint jako bezpieczny, najlepszy model produkcyjny. Zachować wszystkie oryginały, rollbacki i odrzucone warianty. Nie trenować i nie promować wag przed domknięciem powyższych punktów.
