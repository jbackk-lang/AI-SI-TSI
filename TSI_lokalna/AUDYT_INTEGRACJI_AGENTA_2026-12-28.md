# Audyt integracji agenta TSI 1.4 — 2026-12-28

Branch: `import/tsi-lokalna-2026-12-28`

## Cel

Ustalić na podstawie kodu, które elementy poziomu agenta są już rzeczywiście połączone w zwykłym cyklu rozmowy, a które istnieją tylko jako osobne narzędzia lub eksperymenty. Audyt statyczny; bez uruchamiania lokalnego pakietu i bez modyfikowania wag.

## Wynik

TSI 1.4 ma już więcej integracji runtime, niż wynikało z samego przeglądu nazw modułów. Nie należy przepisywać tych elementów ani tworzyć równoległego „nowego rdzenia”. Główna luka nie polega na braku pamięci, workflow czy walidatora, tylko na braku wykazanego, trwałego cyklu przyjmowania korekty odpowiedzi i wykorzystywania jej do poprawy kolejnych odpowiedzi.

### Elementy potwierdzone w cyklu aplikacji

| Obszar | Dowód w kodzie | Ocena |
|---|---|---|
| Koordynacja rozmowy | `tsi_general/assistant.py` — `Assistant.handle` | Aktywny główny koordynator routingu. |
| Pamięć inkubatora | `Assistant.incubator()`, wywołanie `apply` w `handle`, `recall_before_external_lookup` w `route`; `memory_incubator_service.py` | Zintegrowana pamięć profili, cytatów i twierdzeń użytkownika z obsługą konfliktów. |
| Pamięć kontekstu | `context_memory.py` — `memory`, `response`, `latest_response` | Trwały rejestr źródeł i odpowiedzi w obrębie sesji; odpowiedzi są zapisywane z pochodzeniem. |
| Kontrola jakości odpowiedzi | `answer_resolution.py` — `resolve`, `quality` | Aktywna kontrola pustych/uciętych/uszkodzonych odpowiedzi i ograniczona próba odzyskania. Nie jest to ogólny detektor prawdy. |
| Samoweryfikacja | `assistant.py` wywołuje `self_validation.assess`; `self_validation.py` | Aktywna, ale zakresowo ograniczona: przeliczenie, kontrola kroków workflow albo zgodność cytatu ze źródłem. |
| Planowanie i wykonanie | `assistant.py` → `TaskService.reply`; `tsi_shared/tasks.py` → `WorkflowRunner.run` | Rzeczywista ścieżka tekst → plan → lokalne narzędzie → niezależny walidator. |
| Ponowna kontrola workflow | `self_validation.py` → `tsi_shared.tasks.recheck` | Wykonane kroki są ponownie sprawdzane na podstawie planu, wejść, wersji silnika i skrótów odpowiedzi. |
| Przenośność | `START.bat` → `start_tsi.py` → `bootstrap.py` | Standardowy start uruchamia `start_tsi.py`, który wykonuje `relocate()` przed startem serwera. `bootstrap.py` waliduje, że mapowane ścieżki pozostają w ROOT. |

## Najważniejsze ograniczenia

1. **Uczenie wag nie jest częścią zwykłej rozmowy.** `tsi_general/config.json` jawnie ustawia `automatic_training: false`. `LearningController` jest używany w osobnym skrypcie treningowym, a nie w ścieżce `Assistant.handle`.
2. **Trening rehearsal nie dowodzi ogólnej poprawy agenta.** `train_memory_rehearsal_v2.py` jawnie ustawia `held_out_tests_used: False` i `deployed: False`. Mierzy odpowiedzi na przykładach treningowych. Nie wolno przedstawiać tego jako potwierdzonej poprawy ogólnej rozmowy ani automatycznego wdrożenia wag.
3. **Pamięć inkubatora nie jest pamięcią korekt odpowiedzi.** `MemoryIncubatorService` przede wszystkim zapisuje twierdzenia/cytaty użytkownika i przywołuje je z kontrolą konfliktów. W kodzie `Assistant.handle` nie widać kompletnego mechanizmu: „użytkownik wskazuje błąd odpowiedzi → korekta zostaje powiązana z konkretną odpowiedzią → następna odpowiedź uwzględnia zatwierdzoną korektę”.
4. **Samoweryfikacja jest wąska.** `self_validation.py` potrafi ponownie przeliczyć wynik, sprawdzić workflow lub potwierdzić, że cytat występuje w zapisanym źródle. Dla dowolnej interpretacji tekstu zwraca `unresolved`; obecność cytatu nie dowodzi poprawności wnioskowania.
5. **Workflow nie jest ogólnym autonomicznym planerem.** `WorkflowRunner` wymaga jawnego planu, zarejestrowanych walidatorów i obsługuje wyłącznie kroki `read_only`. To bezpieczna baza do zadań, nie dowód samodzielnego wykonywania dowolnych działań.
6. **Moduły źródłowej kontroli odpowiedzi w `tsi_native` nie są automatycznie aktywne.** `answer_feedback_20261101.py` ma formalną kontrolę ról, negacji i relacji w dostarczonym źródle, ale nie znalazłem dowodu, że zwykła ścieżka `Assistant.handle` wywołuje ten moduł. Nie należy zakładać jego integracji tylko na podstawie obecności pliku.
7. **Nie wykonano testu runtime w tej sesji.** Nie uruchomiono lokalnego interpretera, serwera, testów ani treningu. Zawartość `app/LOCAL_PACKAGE_VERIFICATION.json` opisuje wcześniejszy test relokowanego pakietu (72/80 final, 240/240 retention, 0 zmian predykcji), ale nie jest nowym wynikiem z tego audytu.

## Decyzja architektoniczna

Nie tworzyć kolejnego równoległego systemu pamięci, planowania ani walidacji. Zachować obecne połączenia:

`Assistant.handle → TaskService → WorkflowRunner → niezależne walidatory → self_validation`

oraz

`Assistant.handle → MemoryIncubatorService / ContextMemory → answer_resolution → self_validation`

Najpierw dokończyć brakujący cykl korekty odpowiedzi, bez modyfikowania wag:

1. Zidentyfikować istniejący kontrakt API/UI dla oceny odpowiedzi i sprawdzić, czy przekazuje identyfikator konkretnej odpowiedzi.
2. Zapisywać korektę jako osobny, wersjonowany rekord z odnośnikiem do odpowiedzi, treścią pierwotną, poprawioną treścią, źródłem korekty i statusem (proponowana / zatwierdzona / odrzucona).
3. Przy kolejnych podobnych pytaniach przywoływać wyłącznie zatwierdzone korekty, z rozróżnieniem cytatu użytkownika od zweryfikowanego faktu.
4. Dodać testy regresji: korekta nie może nadpisywać historii, mieszać profili ani być traktowana jako prawda bez zatwierdzenia; sprzeczne korekty muszą prowadzić do dopytania.
5. Dopiero po tych testach ocenić osobny, izolowany trening readoutu. Nie trenować aktywnego checkpointu i nie wdrażać wag bez hold-out oraz testów retencji.

## Pliki źródłowe sprawdzone

- `tsi_general/assistant.py`
- `tsi_general/self_validation.py`
- `tsi_general/answer_resolution.py`
- `tsi_general/context_memory.py`
- `tsi_general/memory_incubator_service.py`
- `tsi_general/config.json`
- `tsi_general/start_tsi.py`
- `bootstrap.py`
- `START.bat`
- `app/tsi_shared/tasks.py`
- `app/tsi_shared/workflow.py`
- `app/tsi_shared/workflow_checks.py`
- `tsi_native/learning_controller.py`
- `tsi_native/train_memory_rehearsal_v2.py`
- `tsi_native/answer_feedback_20261101.py`
- `app/LOCAL_PACKAGE_VERIFICATION.json`

## Status

- Audyt statyczny: zakończony.
- Zmiana kodu aplikacji: nie wykonana.
- Test runtime w tej sesji: nie wykonany.
- Trening / zmiana wag: nie wykonane.
- Merge do `main`: nie wykonano.


## Aktualizacja po wdrożeniu obiegu korekty — 2026-12-28

Brakujący obieg korekty został następnie dobudowany na tej gałęzi:
- interfejs pozwala poprawić odpowiedź i jawnie zapisać korektę;
- serwer wiąże korektę z konkretną, aktywną odpowiedzią i profilem pamięci;
- `Assistant.handle` odczytuje korektę przed zwykłym routingiem, ale wyłącznie dla dokładnie tego samego znormalizowanego pytania;
- najnowsza jawnie zapisana korekta zastępuje wcześniejszą przy odczycie;
- poprawka pozostaje oznaczona jako twierdzenie użytkownika, nie jako niezależnie zweryfikowany fakt;
- wagi i checkpointy pozostają bez zmian.

Testy GitHub Actions: 7/7 zaliczone, w tym test HTTP endpointu `/api/feedback` oraz odczytu korekty przez `Assistant.handle` (push run `52379249015`). Test end-to-end na uruchomionej aplikacji Windows nadal jest wymagany.

Szczegóły: [ANSWER_FEEDBACK_INTEGRATION_2026-12-28.md](ANSWER_FEEDBACK_INTEGRATION_2026-12-28.md).


## Aktualizacja: pamięć korekt i staging danych — 2026-12-28

Obieg korekt odpowiedzi został dobudowany i ma teraz testy trwałości. GitHub Actions run `52380429112` zakończył etap testów z wynikiem **11/11 OK**: osiem testów pamięci/korekt (w tym odtworzenie `Store` i reset sesji) oraz trzy testy eksportu.

Nowy `feedback_training_export.py` tworzy wyłącznie przeglądowy JSONL. Wymaga jawnego opt-in, zachowuje provenance, nie twierdzi, że poprawka jest faktem, nie nadpisuje pliku i ustawia `training_eligible: false`. Nie jest podłączony do istniejącego trenera rehearsal.

**Ważna granica:** zaliczenie 11 testów potwierdza ograniczony moduł korekt i eksportu, a nie ogólną zdolność TSI do samodzielnego uczenia. Trening nie został uruchomiony; `LearningController`, `DialogueReadout` i aktywne checkpointy nie zostały zmienione. Nie ma jeszcze niezależnej akceptacji korekt jako prawdziwych danych treningowych, podziału train/validation/hold-out ani porównania baseline/candidate.

Następny etap powinien zacząć się od osobnej bramki ręcznej weryfikacji przykładów oraz izolowanego protokołu ewaluacji. Nie wolno automatycznie przekazywać wszystkich `approved_by_user` do trenera ani aktualizować `active_system.json`.

Przebieg testów: https://github.com/jbackk-lang/AI-SI-TSI/actions/runs/52380429112
