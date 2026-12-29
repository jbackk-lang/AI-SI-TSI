# TSI 1.4 — audyt protokołów treningowych i zależności danych (2026-12-29)

## Zakres i metoda

Przeczytano bezpośrednio odzyskane skrypty treningowe oraz README z archiwum TSI 1.4 w `recovered/tsi14_source_snapshot/TSI/training/`. Jest to audyt statyczny kodu i dokumentacji, nie ponowne wykonanie eksperymentów. Nie odtwarzano treningu, nie pobierano prywatnych datasetów i nie modyfikowano checkpointów.

Sprawdzone źródła:
- `joint-core-2026-10-21/README.md`
- `joint-rehearsal-2026-10-21/code/train_joint_rehearsal.py`
- `joint-rehearsal-2026-10-21/code/finish_joint_rehearsal.py`
- `joint-rehearsal-2026-10-21/README.md`
- `controlled-dialogue-2026-10-22/train_dialogue_readout.py`
- `controlled-dialogue-2026-10-22/README.md`
- `open-dialogue-2026-10-21/prepare_open_dialogue.py`
- `open-dialogue-2026-10-21/train_open_dialogue.py`
- `open-dialogue-2026-10-21/README.md`
- `full-text-memory-2026-10-21/train_full_text.py`

## 1. Joint core — rzeczywisty punkt wyjścia

README opisuje porównanie jednej i dwóch połówek przy identycznych partiach, 60 krokach i wspólnym stanie początkowym. Oba warianty uzyskały identyczne wyniki w nowych zadaniach doboru (23/24, 16/16 nowych definicji, 7/8 faktów). Wcześniejszy zestaw błędów dał 6/8 dla obu, podczas gdy poprzedni model miał 8/8. Nie ma więc dowodu, że dwie połówki były lepsze jakościowo od jednej w tym eksperymencie. Wybór dwóch połówek był decyzją kierunkową, nie wykazaną przewagą.

## 2. Joint rehearsal — co naprawdę było uczone

Skrypt `train_joint_rehearsal.py`:
- wczytuje `joint-core-training-v1/joint.pt`;
- zamraża wszystkie parametry modelu, a następnie odblokowuje wyłącznie macierze query/key/gate drugiej połówki i `source_position`;
- wykonuje maksymalnie 400 kroków;
- w każdej partii wykorzystuje 3 przykłady faktograficzne i 1 przykład definicji;
- stosuje wskazówkę wyłącznie do drugiej połówki: co drugi krok w pierwszych 100, co czwarty w kolejnych 100, bez wskazówek w ostatnich 200;
- dobiera checkpoint na podstawie świeżego dev NLL, z ograniczeniem regresji definicji; testy końcowe nie uczestniczą w gradientach ani doborze kroku;
- sprawdza, czy wszystkie zamrożone parametry pozostały bitowo niezmienione oraz czy checkpoint po ponownym wczytaniu daje identyczne wyjście.

Dane nie pochodzą wyłącznie z jednego trwałego pliku datasetu. Skrypt łączy istniejące rekordy z `dual-correction-curriculum-v1/dataset.json` i `definition-training-v1/dataset.json` z 96 syntetycznie wygenerowanymi przykładami treningowymi oraz oddzielnymi 24 przykładami dev i 24 test. Dodatkowo odwołuje się do wcześniejszego `dual-core-v1/dataset.json`. To oznacza, że dokładne odtworzenie wymaga całego zestawu plików wejściowych i poprzedniego checkpointu, a nie tylko skryptu.

README raportuje wynik bez wskazówek:
- old_errors: 6/8 → 8/8
- original_sources: 12/16 → 12/16
- original_dev: 9/14 → 9/14
- dictionary_40: 17/40 → 19/40
- old_language: 5/7 → 5/7
- new_definitions: 16/16 → 16/16
- fresh_facts: 23/24 → 24/24
- historyczne zadania łącznie: 49/85 → 53/85
- żadna wcześniej poprawna odpowiedź w porównywanych zestawach nie została utracona.

To jest konkretny, dodatni wynik ograniczonego eksperymentu. Nie dowodzi jednak swobodnej rozmowy ani generalizacji do dowolnej wiedzy. Wagi bazowych generatorów i pamięci H512 były zamrożone; adaptowały się wybrane macierze odczytu, pozycji i bramki.

## 3. Controlled dialogue — mały readout, nie trening całego TSI

Skrypt `train_dialogue_readout.py`:
- ładuje chroniony checkpoint rehearsal;
- zamraża cały wspólny model;
- uczy dodatkowy `DialogueReadout` (dwa bloki przyczynowego transformera i odczyt słownika), 1 285 376 parametrów;
- używa wyłącznie podziału `train` do gradientów, `dev` do doboru kroku, a `test` nie służy do selekcji;
- zapisuje SHA256 checkpointu źródłowego w checkpointach readoutu;
- oznacza wynik jako `deployed: false`.

README mówi o 4/4 pełnych odpowiedziach na czterech ćwiczonych przykładach po dwóch seriach. Są to przykłady treningowe, zatem wynik pokazuje zapamiętanie/przyswojenie konkretnych przykładów, nie generalizację. Rdzenie i tor pracy ze źródłami nie były aktualizowane.

## 4. Open dialogue — odrębny eksperyment, który odblokowuje generatory

To ważne rozróżnienie względem controlled dialogue. `prepare_open_dialogue.py` pobiera polską część OpenAssistant OASST1, filtruje odpowiedzi, odrzuca zbyt długie przykłady bez cichego obcinania i deduplikuje znormalizowane prompty. Podział odbywa się po całym `message_tree_id` przez hash, dzięki czemu gałąź rozmowy nie powinna przecinać train/dev/test. Manifest deklaruje Apache-2.0 i odsyła do zachowanej licencji źródłowej.

`train_open_dialogue.py`:
- startuje z `joint-rehearsal-protected-v1/candidate.pt`;
- odblokowuje oba generatory bazowe i `sync_logit`;
- trenuje na 2 prawdziwych przykładach dialogowych i 2 przykładach replay ze starszego curriculum w każdym kroku;
- ogranicza regresję na retention NLL do 10% względem baseline;
- wybiera checkpoint według dev NLL, a test nie służy do selekcji;
- jawnie ostrzega, że NLL nie jest miarą poprawności rozmowy i że wyjścia wymagają inspekcji;
- nie wdraża wyniku.

To jest właściwy eksperyment w odzyskanym łańcuchu, w którym zmieniano wagi obu generatorów. Nie wolno utożsamiać go z małym readoutem controlled-dialogue. Dla pełnej reprodukcji potrzebne są oryginalne `curated.json`, `curriculum.json`, tokenizer i dokładny checkpoint wejściowy. Te dane nie są częścią wyselekcjonowanego publicznego source export.

## 5. Full-text memory — osobna linia zależności

`train_full_text.py` ładuje:
- bazowy generator z `native-source-dialogue-2026-10-20/artifacts/candidate.pt`;
- retained model z `tsi_shared/artifacts/shared_evidence/model.pt`;
- poprzedni checkpoint `joint-v1/candidate.pt`;
- tokenizer z lokalnego `tokenizer.json`;
- curriculum z lokalnego `curriculum.json`.

Trening odblokowuje wszystkie wagi dekodera, ale raport wskazuje `h512_changed: false`. Dobór checkpointu opiera się na dev loss z ograniczeniem retention loss; test nie służy do selekcji. Skrypt ma twardo wpisane ścieżki Windows do zewnętrznego drzewa projektu. To blokuje przenośne odtworzenie bez odtworzenia zależności i konfiguracji środowiska. Ta gałąź nie może być automatycznie łączona z joint-rehearsal.

## 6. Wnioski o pochodzeniu i reprodukowalności

1. Mamy już konkretne protokoły i wejściowe zależności nazwane w skryptach, ale nie pełny łańcuch kryptograficzny dla wszystkich wejść.
2. Hash source checkpointu w rodzinie causal readout potwierdza pochodzenie readoutu od konkretnego bazowego checkpointu; nie dowodzi jakości samego readoutu.
3. Joint rehearsal jest w znacznej mierze odtwarzalny tylko wtedy, gdy odzyskamy i zahashujemy wszystkie jego pliki wejściowe oraz tokenizer osadzony/użyty przez model.
4. Open dialogue ma dobrą zasadę splitu po całym drzewie rozmowy, ale bez oryginalnego datasetu, manifestu, tokenizera i wejściowego checkpointu nie da się niezależnie odtworzyć eksperymentu.
5. Full-text memory zależy od co najmniej dwóch dodatkowych checkpointów i oddzielnego tokenizera; sam jego plik `candidate.pt` nie wystarcza do reprodukcji.
6. README i skrypty konsekwentnie deklarują `deployed: false`. Żaden z tych wyników nie powinien być automatycznie promowany do aktywnego modelu.

## Następny etap

Następny audyt powinien połączyć manifesty i SHA256 konkretnych wejść: datasetów, tokenizera, checkpointów bazowych, konfiguracji i wyników. Należy też zweryfikować, czy zapisane w archiwum raporty wynikowe odpowiadają dokładnie checkpointom wymienionym w inwentarzu. Do czasu tej weryfikacji zachować wszystkie warianty i nie uruchamiać treningu ani nie podmieniać aktywnych wag.
