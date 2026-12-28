# Integracja pamięci korekt odpowiedzi TSI 1.4 — 2026-12-28

Branch: `import/tsi-lokalna-2026-12-28`

## Co zostało dobudowane

Dodano brakujący, jawny cykl korekty odpowiedzi, wykorzystujący istniejący magazyn SQLite, wersjonowaną `ContextMemory`, istniejący serwer lokalny i interfejs rozmowy.

### Przepływ

1. Po odpowiedzi TSI `ContextMemory.response()` zapisuje ją jako wersjonowany rekord i zwraca referencję `{id, revision}`.
2. Interfejs rozmowy pokazuje przy odpowiedzi opcję „Popraw odpowiedź i zapamiętaj”.
3. Użytkownik wpisuje poprawioną wersję i świadomie zapisuje ją przez `POST /api/feedback`.
4. `AnswerFeedbackMemory` sprawdza, czy referencja należy do bieżącej sesji i wskazuje istniejącą odpowiedź. Nie przyjmuje dowolnego, spreparowanego identyfikatora.
5. Poprawka zostaje zapisana w tej samej bazie SQLite, ale w osobnej tabeli `answer_feedback`, pod profilem pamięci użytkownika.
6. Przy kolejnym pytaniu w trybie `auto` TSI sprawdza dokładne, znormalizowane brzmienie pytania. Jeśli istnieje jedna zgodna poprawka, zwraca ją przed zwykłym routingiem.
7. Jeśli użytkownik zapisze kolejną poprawkę do identycznego pytania, jest ona traktowana jako najnowsza jawna korekta i zastępuje wcześniejszą przy odczycie. Starsze wpisy pozostają w historii.

## Granice i zabezpieczenia

- Dopasowanie jest celowo ścisłe: normalizacja Unicode, wielkości liter, białych znaków i końcowej interpunkcji. Nie ma niepewnego dopasowania semantycznego.
- Poprawka jest oznaczona jako `user_provided_correction`, a nie jako zweryfikowany fakt.
- Pamięć jest izolowana profilem; nie miesza korekt między profilami.
- Referencja odpowiedzi jest sprawdzana względem aktywnego rekordu `tool_result` w tej samej sesji.
- Kolejna, jawnie zapisana korekta zastępuje wcześniejszą wersję; nie ma automatycznego rozstrzygania podobnych pytań.
- Nie zmieniono wag, checkpointów ani konfiguracji treningu.
- Nie uruchomiono automatycznego treningu. To pamięć korekt i ich ponowne wykorzystanie, nie trening modelu.
- Odpowiedzi z żądaniem samoweryfikacji nie otrzymują formularza korekty.

## Zmienione i dodane pliki

- `tsi_general/answer_feedback.py` — trwały magazyn korekt, dopasowanie dokładnego pytania, odczyt dokładnego pytania i wybór najnowszej jawnej poprawki.
- `tsi_general/context_memory.py` — zwracanie referencji wersji zapisanej odpowiedzi.
- `tsi_general/assistant.py` — odczyt zatwierdzonej korekty przed zwykłym routingiem.
- `tsi_general/server.py` — endpoint `/api/feedback`, kontrola pochodzenia referencji i fallback rejestracji odpowiedzi dla ścieżek wcześniejszego powrotu.
- `tsi_general/web/index.html` — formularz poprawki przy odpowiedzi oraz wybór przy konflikcie.
- `tsi_general/tests/test_answer_feedback.py` — testy izolacji profili, ścisłego dopasowania, najnowszej poprawki, integracji z Assistant.handle i walidacji referencji.
- `.github/workflows/tsi-answer-feedback.yml` — izolowany workflow testowy dla tej funkcji.

## Weryfikacja

- Składnia nowego modułu `answer_feedback.py`: sprawdzona przez parser AST.
- GitHub Actions: **6/6 testów przechodzi** dla bieżącej integracji (push run `52378743290`, commit `42c21349f0bf3d99a346b001f65b9ae26f3bb958`).
- Test obejmuje również faktyczne wywołanie `Assistant.handle`, które zwraca zapisaną korektę przed zwykłym routingiem.
- Testy obejmują izolację profili, dokładność dopasowania, wybór najnowszej jawnej korekty, walidację referencji i brak dopasowania dla podobnego, ale innego pytania.
- Pełny zestaw testów repozytorium i test uruchomionej aplikacji Windows nie były jeszcze wykonywane.

## Następny etap

1. Potwierdzić zielony wynik izolowanego unittest w GitHub Actions.
2. Przeprowadzić test HTTP na lokalnym pakiecie: odpowiedź → zapis poprawki → nowa rozmowa w tym samym profilu → ponowne identyczne pytanie → odczyt poprawki.
3. Dodać test, że pytanie podobne, ale nieidentyczne, nie dostaje starej korekty.
4. Dopiero po stabilnym cyklu ocenić osobny mechanizm uczenia readoutu na izolowanej kopii i zbiorze hold-out.

## Status

- Kod korekty i pamięci: dodany do gałęzi importowej.
- UI i API: podłączone statycznie w kodzie.
- Testy jednostkowe funkcji: 6/6 zaliczone w GitHub Actions.
- Test end-to-end HTTP na uruchomionej aplikacji Windows: nie wykonany.
- Wagi / checkpointy: bez zmian.
- Merge do `main`: nie wykonano.
