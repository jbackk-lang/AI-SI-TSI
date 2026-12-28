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
- `tsi_general/web/index.html` — formularz poprawki przy odpowiedzi i komunikat o zapisanej korekcie.
- `tsi_general/tests/test_answer_feedback.py` — testy izolacji profili, ścisłego dopasowania, najnowszej poprawki, integracji z Assistant.handle i walidacji referencji.
- `.github/workflows/tsi-answer-feedback.yml` — izolowany workflow testowy dla tej funkcji.

## Weryfikacja

- Składnia nowego modułu `answer_feedback.py`: sprawdzona przez parser AST.
- GitHub Actions: **7/7 testów przechodzi** dla bieżącej integracji (push run `52379249015`).
- Test obejmuje faktyczne wywołanie `Assistant.handle` w nowej sesji, żądanie HTTP do `/api/feedback`, zapis w profilu i ponowny odczyt.
- Testy obejmują izolację profili, dokładność dopasowania, wybór najnowszej jawnej korekty, walidację referencji, brak dopasowania dla podobnego pytania, obsługę HTTP i ponowne użycie korekty w nowej sesji.
- Pełny zestaw testów repozytorium i test uruchomionej aplikacji Windows nie były jeszcze wykonywane.

## Następny etap

1. Przeprowadzić test na lokalnym pakiecie Windows: odpowiedź → zapis poprawki → nowa rozmowa w tym samym profilu → ponowne identyczne pytanie → odczyt poprawki.
2. Sprawdzić zachowanie po restarcie aplikacji i po resecie rozmowy.
3. Dopiero po stabilnym cyklu ocenić osobny mechanizm uczenia readoutu na izolowanej kopii i zbiorze hold-out.

## Status

- Kod korekty i pamięci: dodany do gałęzi importowej.
- UI i API: podłączone statycznie w kodzie.
- Testy jednostkowe i HTTP funkcji: 7/7 zaliczone w GitHub Actions.
- Test end-to-end HTTP na uruchomionej aplikacji Windows: nie wykonany.
- Wagi / checkpointy: bez zmian.
- Merge do `main`: nie wykonano.


## Aktualizacja: trwałość i bezpieczny eksport — 2026-12-28

- Dodano test trwałości korekty po ponownym utworzeniu `Store` i resecie sesji. Łącznie obieg korekt ma 8 testów.
- Dodano `feedback_training_export.py`: eksport JSONL wymaga jawnego `confirm_user_approved_data=True`, zapisuje pochodzenie korekty, nie eksportuje profilu ani sesji, nie nadpisuje istniejącego pliku i zawsze oznacza `training_eligible: false`.
- Eksport jest wyłącznie materiałem do ręcznego przeglądu. Nie jest wejściem dla `train_memory_rehearsal_v2.py` i nie uruchamia treningu.
- Pierwszy test eksportu wykrył błąd zapisu znaku nowej linii (`newline="\\\\n"`). Poprawiono go w commicie `b6eef3492dff2bee6b2bc5d7a0fcbe2afe631d21`.
- GitHub Actions run `52380429112` wykonał wszystkie 11 testów: **11/11 OK** (8 testów pamięci/korekt + 3 testy eksportu).
- Nie uruchomiono treningu, nie zmieniono wag ani aktywnych checkpointów.
- Nadal wymagane: test na rzeczywistym pakiecie Windows oraz pełny test end-to-end po restarcie aplikacji.

Link do przebiegu: https://github.com/jbackk-lang/AI-SI-TSI/actions/runs/52380429112
