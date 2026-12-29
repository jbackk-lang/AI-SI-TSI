# TSI 1.4 — doprecyzowanie pochodzenia i wyników eksperymentów treningowych
Data audytu: 2026-12-29

## Zakres
Porównano zachowane skrypty treningowe, README/RESULT/WYNIKI oraz wcześniejszy audyt SHA-256 checkpointów. Jest to audyt statyczny repozytorium i dokumentacji. Nie uruchamiano treningu, nie odtwarzano modeli, nie modyfikowano wag ani paneli.

## 1. Joint core → Joint rehearsal: łańcuch jest spójny na poziomie kodu i wskazanych hashy
Joint core README opisuje 60 kroków i dwa warianty (jedna/dwie połówki). W nowych zadaniach oba warianty remisują; wcześniejsze błędy: 6/8 dla obu. Dwie połówki zostały wybrane do dalszego rozwoju, ale README wyraźnie nie wykazuje przewagi jakościowej ani wdrożenia.

Skrypt `joint-rehearsal-2026-10-21/code/train_joint_rehearsal.py`:
- wczytuje `joint-core-training-v1/joint.pt`;
- tworzy 96 syntetycznych przykładów train oraz 24 dev i 24 test;
- łączy fakty z `dual-correction-curriculum-v1/dataset.json` z definicjami z `definition-training-v1/dataset.json` oraz starszymi zadaniami z `dual-core-v1/dataset.json`;
- zamraża parametry bazowe i trenuje wybrane macierze query/key/gate drugiej połówki oraz pozycje źródeł;
- wykonuje 400 kroków, stopniowo wycofując podpowiedzi; ostatnie 200 kroków jest bez podpowiedzi;
- używa dev NLL do selekcji i osobnego limitu regresji definicji; test nie jest używany do gradientów ani selekcji;
- sprawdza niezmienność pozostałych parametrów i round-trip modelu.

README Joint Rehearsal podaje 49/85 → 53/85 w historycznych zadaniach, bez utraty wcześniejszych poprawnych odpowiedzi w badanych grupach, oraz poprawę świeżych faktów 23/24 → 24/24. To jest najlepszy dodatni wynik w zbadanych eksperymentach, ale zakres pozostaje wąski: krótkie źródła i odpowiedzi, nie swobodna rozmowa ani uczenie dowolnej wiedzy. Starsze zestawy są regresją historyczną, nie ślepym testem.

Wcześniejszy audyt SHA-256 potwierdził:
- Joint core `artifacts/joint.pt` i Joint Rehearsal `artifacts/rollback.pt` są identyczne bajtowo: `6360f8a99672e5b23fa0611698662da7392daf7c48670b1c813cc507e1c14ef3`.
- Joint Rehearsal `artifacts/model.pt` to inny, końcowy kandydat: `f338994f474d19113f19ca9a8027e50ff2e20240aa83d3b9546cb0042b465b66`.
- Ten sam hash bazowego modelu jest wskazany jako `source_checkpoint_sha256` w wariantach Controlled Dialogue i Open Dialogue.

**Pozostała luka:** skrypt Joint Rehearsal zapisuje surowy run w `joint-rehearsal-v1`, natomiast skrypt kończący pakuje wyniki z `joint-rehearsal-protected-v1`. README jest dokumentem spakowanego eksperymentu. Pełne dopasowanie plików pośrednich z obu katalogów do opublikowanego `model.pt` wymaga jeszcze odczytu manifestów/raportów wynikowych z archiwum i porównania ich hashy. Nie należy traktować samego README jako kryptograficznego dowodu każdego pliku pośredniego.

## 2. Open Dialogue: dwa różne protokoły nie mogą być utożsamiane
Zachowany `RESULT.md` opisuje przebieg:
- 120 kroków, wybór kroku 40;
- 53 train, 10 control, 8 test oraz 1002 replay;
- test NLL 6.2430 → 5.8440;
- fakty 8/8, definicje 6/16 (wcześniej 16/16), nowe rozmowy 0/8 w ręcznej ocenie spójności i zgodności z pytaniem;
- siedem odpowiedzi zawierało artefakt `S2]`, jedna była niespójnym zdaniem;
- wariant odrzucono, nie wdrożono.

Natomiast zachowany `train_open_dialogue.py` tworzy osobny katalog `run-v2`, ma limit 240 kroków / 420 sekund, selekcję co 20 kroków, miesza 2 przykłady dialogu + 2 replay, ma oddzielny warunek retencji i jawnie zapisuje hash źródła. Nie ma podstaw, aby przypisać wyniki 120-krokowego `RESULT.md` do tego skryptu run-v2. Wcześniejszy audyt SHA potwierdził, że checkpointy Open Dialogue wskazują bazę Joint Rehearsal przez hash, ale to nie łączy ich automatycznie z raportem 120-krokowym.

**Wniosek:** wynik Open Dialogue opisany w RESULT.md jest negatywny i odrzucony. Run-v2 pozostaje osobnym przebiegiem, którego protokół i wyniki muszą być dopasowane do jego własnych plików `run-v2/protocol.json`, `report.json`, `best.pt` i `candidate.pt`. Nie przenosić wyniku jednego przebiegu na drugi.

## 3. Full-text memory: poprawka aplikacji i eksperyment wag to dwa odrębne wyniki
`full-text-v1/WYNIKI.md` rozdziela:
1. poprawkę wersjonowania źródeł rozmowy — testy rejestru/korekty/cofania/izolacji i test aplikacyjny 13/13;
2. nową konstrukcję sieci jako niewdrożony kandydat — 4,958,102 parametrów, z czego 2,344,997 uczonych w tej próbie; trening zatrzymany po wzroście błędu rozwojowego 0.407 → 0.599 → 0.887; zachowany krok 75.

Wyniki generowania nie pokazują poprawy jakości:
- fakty 5/16 → 5/16;
- definicje 0/16 → 0/16;
- poprawne „brak informacji” 7/8 → 2/8;
- wybór źródła 15/16 → 16/16.
Kandydat nie zastąpił aktywnego modelu. Poprawka aplikacyjna może być wartościowa niezależnie od negatywnego wyniku eksperymentu wagowego; nie należy ich łączyć w jeden werdykt.

Skrypt `train_full_text.py` tworzy checkpoint jako słownik `config`, `weights`, `step`, bez jawnego pola `format`. Wcześniejszy inventory wykazał:
- `full-text-v1/candidate.pt`: SHA-256 `e7d518b0005c48db7a55f636de84c2a55cd6f3626e0f2d26cfc223d27acca43d`, brak pola `format`;
- `full-text-v1/model.pt`: SHA-256 `06fe3f89af12043e3111584fc848ddc89d6fc35f9d31a0c2ac64f4be774681fb`, format `tsi_full_text_h512_v1`, step 75.
Są to różne pliki. Nie wolno ich utożsamiać tylko na podstawie wspólnego katalogu lub numeru kroku. Właściwy loader musi być potwierdzony na podstawie konkretnego artefaktu i jego struktury.

## 4. Aktualna klasyfikacja eksperymentów
| Eksperyment | Ocena na podstawie zachowanych dowodów | Status |
|---|---|---|
| Joint core, 60 kroków | remis wariantów; brak dowodu przewagi dwóch połówek | baza badawcza |
| Joint rehearsal, 400 kroków | dodatni, ograniczony wynik; bez utraty w badanych historycznych odpowiedziach | główny kandydat do dalszej walidacji |
| Controlled Dialogue readout | 4/4 na ćwiczonych przykładach; brak dowodu generalizacji | eksperymentalny |
| Open Dialogue RESULT.md | pogorszenie definicji i niespójne nowe rozmowy | odrzucony |
| Open Dialogue run-v2 | odrębny protokół; brak bezpiecznego przypisania wyniku RESULT.md | nierozstrzygnięty |
| Full-text memory – poprawka aplikacji | 13/13 testów wersjonowania/izolacji w raporcie | funkcjonalna poprawka, niezależna od wag |
| Full-text memory – kandydat wag | brak poprawy faktów/definicji, pogorszenie „brak informacji” | nie promować |

## 5. Co pozostaje przed decyzją o modelu
1. Odczytać i dopasować kompletne `protocol.json`, `report.json`, `comparison.json`, `artifact.json` oraz SHA-256 z Joint Rehearsal package i raw run.
2. Oddzielnie odtworzyć pełny wynik Open Dialogue run-v2 i sprawdzić, czy kandydat jest tym, którego hash widnieje w inventory.
3. Potwierdzić dokładny loader dla obu plików Full-text candidate/model i ich zależności (native generator, retained H512, tokenizer, base checkpoint).
4. Dopiero potem przejść do rodzin checkpointów evidence/matrix/role/dual-core i do audytu prywatności/licencji danych.

## Ograniczenia i decyzje bezpieczeństwa
- To audyt źródła i istniejących raportów, nie ponowny eksperyment.
- Nie wykonano treningu ani inferencji na checkpointach.
- Nie zmieniono ani nie wdrożono żadnych wag.
- Nie usunięto żadnych danych źródłowych.
- Nie uznano spadku NLL za dowód jakości odpowiedzi.
- Nie promuje się żadnego checkpointu do produkcji na podstawie tego raportu.
