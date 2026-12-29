# TSI 1.4 — korekta oceny eksperymentów dialogowych i pamięci (2026-12-29)

## Powód korekty

Porównano nie tylko skrypty treningowe, ale również zachowane raporty wynikowe. Sam kod określa zamierzony protokół; o tym, czy kandydat został zaakceptowany, rozstrzygają raporty i decyzje zapisane obok eksperymentu. Wcześniejszy audyt protokołów opisywał Open Dialogue jako eksperyment, w którym zmieniano oba generatory, ale nie podkreślał wystarczająco jasno, że zachowany wynik został odrzucony. Poniżej rozdzielono protokół, raportowany wynik i status.

## 1. Open Dialogue — kandydat odrzucony

Plik `RESULT.md` z 21.10.2026 jest jednoznaczny:
- zbiór: 53 przykłady treningowe, 10 kontrolnych, 8 testowych;
- replay: 1002 wcześniejsze przykłady;
- wykonano 120 kroków na CPU, wybrano krok 40 według kontrolnego NLL;
- zmieniono 83 tensory, w tym wagi generatorów obu połówek;
- testowe NLL spadło z 6.2430 do 5.8440 (6.4%);
- mimo poprawy NLL wynik został odrzucony: fakty 8/8, ale definicje spadły z wcześniejszych 16/16 do 6/16; nowe rozmowy uzyskały 0/8 w ręcznej ocenie spójności i zgodności z pytaniem;
- siedem odpowiedzi zawierało pozostałość „S2]”, jedna była niespójnym zdaniem;
- niczego nie wdrożono, a wcześniejsze zaakceptowane wagi pozostały nietknięte.

**Wniosek:** Open Dialogue jest dowodem, że zmiana wag obu generatorów i spadek NLL nie wystarczyły do poprawy rozmowy. Ten wariant nie może być kandydatem do wdrożenia. To ważny negatywny wynik, który należy zachować, a nie pomijać.

### Rozbieżność między skryptem a raportem

`train_open_dialogue.py` zawiera ustawienia run-v2: maksymalnie 240 kroków, 2 przykłady dialogowe + 2 replay na krok, osobny próg retention NLL i wyjściowy katalog `run-v2`. Zachowany `RESULT.md` raportuje 120 kroków, 53/10/8 przykładów i 1002 replay. Nie ma wystarczającego dowodu, że ten raport jest wynikiem dokładnie tego skryptu/run-v2. Nie wolno łączyć obu zapisów w jeden potwierdzony przebieg. To luka provenance wymagająca dopasowania plików `protocol.json`, `report.json`, checkpoint hash i katalogu konkretnego runu.

## 2. Full-text memory — niewdrożony kandydat z pogorszeniem

`full-text-v1/WYNIKI.md` dokumentuje:
- konstrukcję kandydata z zachowanym H512, nowym generatorem i połączeniami;
- 4 958 102 parametrów, z czego 2 344 997 uczonych w tej próbie;
- trening zatrzymany po wzroście błędu rozwojowego 0.407 → 0.599 → 0.887; zachowano krok 75;
- stare wagi pozostały bitowo identyczne;
- na tym samym nowym teście fakty: 5/16 → 5/16, definicje: 0/16 → 0/16, odpowiedź „brak informacji”: 7/8 → 2/8, wybór źródła: 15/16 → 16/16;
- raport wprost stwierdza, że kandydat nie poprawił jakości odpowiedzi i nie zastąpił działającego modelu.

To kolejny przykład, w którym poprawa pojedynczego wskaźnika (wybór źródła) nie oznacza poprawy odpowiedzi jako całości. Kandydat nie powinien być promowany.

## 3. Controlled Dialogue — ograniczony sukces, bez dowodu generalizacji

README z 22.10.2026 potwierdza cztery pełne poprawne odpowiedzi na czterech ćwiczonych przykładach po dwóch seriach. Dokument sam określa to jako przyswojenie przykładów uczących, a nie generalizację. Rdzenie i dotychczasowy tor pracy ze źródłami nie zostały zmienione. Nie wdrożono wyniku.

To nie jest sprzeczne z odrzuceniem Open Dialogue: są to inne eksperymenty, o innym zakresie trenowanych parametrów i innych kryteriach oceny.

## 4. Joint Rehearsal — zachować jako najlepiej udokumentowany dodatni wynik ograniczony

W przeciwieństwie do dwóch powyższych odrzuconych kandydatów, Joint Rehearsal ma protokół ochrony parametrów, zanik podpowiedzi, selekcję na dev i końcową ocenę bez podpowiedzi. `finish_joint_rehearsal.py` dodatkowo porównuje przed/po na tych samych promptach i zapisuje listy naprawionych oraz utraconych przypadków. Zachowany README podaje poprawę historycznego wyniku 49/85 → 53/85 bez utraty wcześniejszych poprawnych odpowiedzi w badanych grupach.

Jednak nadal trzeba zweryfikować, czy checkpoint SHA z audytu metadanych odpowiada dokładnie temu `joint-rehearsal-protected-v1/candidate.pt`, a nie innemu wariantowi o tym samym formacie. Dopiero zgodność hashów i raportu `comparison.json` pozwoli uznać łańcuch za kryptograficznie potwierdzony.

## 5. Konsekwencje dla dalszej pracy

1. Nie wybierać checkpointu na podstawie samego NLL.
2. Open Dialogue i Full-text candidate oznaczyć jako odrzucone/niewdrożone, z zachowaniem ich wyników jako ważnych negatywnych eksperymentów.
3. Controlled Dialogue zachować jako dowód ograniczonego uczenia przykładów, nie kompetencji ogólnej.
4. Joint Rehearsal traktować jako najlepiej udokumentowany dodatni kandydat do dalszej weryfikacji, ale jeszcze nie jako gotowy model produkcyjny.
5. Kolejny krok: dopasować raporty `protocol.json`, `report.json`, `comparison.json` i rzeczywiste SHA256 checkpointów do wpisów pełnego inventory. Nie uruchamiać treningu ani nie zmieniać aktywnych wag w ramach tego audytu.
