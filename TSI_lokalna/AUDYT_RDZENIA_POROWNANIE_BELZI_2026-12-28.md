# Audyt rdzenia TSI 1.4 — porównanie importu z materiałami Belzi

Data: 2026-12-28
Zakres: odczyt źródeł z gałęzi `import/tsi-lokalna-2026-12-28` repozytorium AI-SI-TSI oraz materiałów audytowych i implementacji WorkflowRunner w repozytorium Belzi.
Status: audyt wstępny; bez modyfikacji kodu aplikacji, bez uruchamiania treningu i bez scalania gałęzi.

## 1. Potwierdzone elementy w imporcie TSI_lokalna

- `tsi_general/assistant.py` jest rzeczywistym koordynatorem aplikacji. Inicjalizuje Store, EvidenceGate, LanguageService, SkillsService i DialogueService; posiada osobną obsługę pamięci przez `MemoryIncubatorService`.
- `tsi_general/dialogue_service.py` realizuje lokalny stan semantyczny rozmowy, analizę znaczenia, pracę na źródłowym tekście, streszczanie i transformacje tekstu. To implementacja lokalna/regułowo-strukturalna, nie dowód na ogólne rozumienie języka.
- `tsi_general/self_validation.py` ma ścieżki ponownego sprawdzania zapisanej odpowiedzi. Zakres kontroli jest ograniczony do dostępnych walidatorów (m.in. przeliczenie, kontrola zapisanego workflow i sprawdzenie obecności cytatu); nie potwierdza automatycznie całej interpretacji.
- `app/tsi_shared/workflow.py` zawiera WorkflowRunner z walidacją planu, checkpointami, blokadą współbieżności, kontrolą integralności, wznawianiem i niezależnym walidatorem. Sam plik deklaruje, że nie jest planerem języka naturalnego ani połączeniem z zewnętrznym AI. Akceptuje wyłącznie kroki `read_only`.
- `app/tsi_shared/workflow_checks.py` rejestruje kontrole dla równań liniowych, źródeł, matematyki, sygnałów i szkiców budżetowych.
- `tsi_native/learning_controller.py` wykonuje transakcyjne przyjęcie lub rollback aktualizacji parametrów modułu oraz stanu optymalizatora i RNG. Jest to mechanizm treningowy, nie dowód, że trening uruchamia się w zwykłej rozmowie.
- `tsi_native/dialogue_readout.py` definiuje trenowalny odczyt dialogowy, ale funkcje `hidden` i `answer` są oznaczone `torch.inference_mode()`; reprezentacja wspólnego rdzenia jest zamrożona w tej ścieżce.

## 2. Przenośność konfiguracji — mechanizm już istnieje

`tsi_general/config.json` zawiera bezwzględne ścieżki Windows dla `engine`, Pythona i workerów. Jednak import zawiera również `bootstrap.py` oraz `PORTABLE_PATHS.json`: bootstrap przepisuje wskazane pola na ścieżki pakietowe, a następnie uruchamia launcher. W szczególności mapuje silnik na `app`, interpreter na `python/python.exe`, worker i manifest na `tsi_native`. Dlatego same bezwzględne ścieżki w zapisanym configu **nie są dowodem blokady przenośności**, o ile użytkownik uruchamia paczkę przez właściwy bootstrap.

Pozostaje do dynamicznego sprawdzenia, czy wszystkie wpisy `PORTABLE_PATHS.json` wskazują istniejące pliki i czy pełny start po przeniesieniu katalogu działa. W `active_system.json` pozostają też historyczne ścieżki absolutne w polach raportów/backupów; należy sprawdzić, czy runtime ich nie wymaga.

Konfiguracja deklaruje `automatic_training: false`, natomiast `memory_incubator.enabled: true`. Zatem włączona pamięć nie oznacza automatycznej aktualizacji wag.

## 3. Co wnosi Belzi

Materiały Belzi dokumentują oryginalne ścieżki:
- `ORIGINAL_SELF_REPAIR_SOURCE_AUDIT_2026-11-20.md`: rozdziela autokorektę podczas inferencji, weryfikację względem źródła, pamięć SQLite i osobny trening `train_memory_rehearsal_v2`. Raport stwierdza, że nie są one jednym automatycznie aktywnym procesem.
- `ORIGINAL_APP_ENTRYPOINT_INTEGRATION_2026-11-21.md`: dokumentuje połączenie oryginalnego `Assistant` z inkubatorem pamięci oraz osobne punkty wejścia TSI i MUZ. Jednocześnie wskazuje, że produkcyjne podłączenie LearningController i wpływ na zwykłą rozmowę nie zostały dowiedzione.
- `step_217/REPORT-step-217.md`: opisuje rzeczywisty test MatrixCore + WorkflowRunner + walidatora dla `2*x=6` oraz testy zabezpieczonego recheck. Zakres nie obejmował pełnej regresji dialogu, pamięci i wszystkich narzędzi.

Ważne: raporty Belzi są materiałem dowodowym o wcześniejszych testach i źródłach, nie zastępują odtworzenia testów na aktualnie zaimportowanym drzewie.

## 4. Ocena względem celu „agent poziomu 3”

Obecny kod ma realne komponenty agenta: koordynator, stan rozmowy, pamięć, moduły umiejętności, narzędzia, workflow i walidację. Nie ma jednak podstaw, by uznać poziom 3 za osiągnięty bez testu całej ścieżki end-to-end.

Największe luki do rozstrzygnięcia:
1. Czy aktywny runtime uruchamia właściwy rdzeń i moduły z tej paczki, bez odwołań do starej ścieżki z komputera autora.
2. Czy swobodna prośba użytkownika jest przekształcana w plan i wykonywana przez WorkflowRunner, czy plan musi być dostarczony przez osobny kod/tryb.
3. Czy pamięć jest zapisywana, przywoływana i rozdzielana per profil po restarcie.
4. Czy korekta odpowiedzi wpływa na kolejne odpowiedzi; oddzielnie należy mierzyć pamięć faktów i zmianę wag.
5. Czy LearningController i trening DialogueReadout są rzeczywiście wywoływane w aktywnej aplikacji, z testami regresji i rollbackiem.
6. Czy wszystkie wczesne ścieżki zwrotu w Assistant zachowują wspólną obsługę historii, walidacji i pamięci.

## 5. Bezpieczny plan dalszej pracy

- Najpierw odtworzyć zależności i punkt wejścia z importu; nie uruchamiać skryptów checkpointów ani treningu na oryginalnych wagach.
- Utworzyć izolowaną kopię testową z katalogami runtime i bazą SQLite tymczasową.
- Zbudować testy end-to-end: zwykła rozmowa, doprecyzowanie, pamięć po restarcie, sprzeczne fakty, samoaudyt, workflow z zależnością, przerwanie/wznowienie i kontrolowana korekta.
- Zmierzyć osobno: jakość odpowiedzi, trafność przywołania pamięci, trwałość po restarcie, zmianę parametrów i regresje.
- Dopiero po wynikach poprawić konfigurację ścieżek i integrację. Nie scalać importu z `main` przed audytem sekretów, licencji i testami.

## 6. Werdykt wstępny

TSI 1.4 nie jest pustym szkieletem: ma rozbudowane, rzeczywiste moduły aplikacyjne i mechanizmy kontroli. Nie jest jednak jeszcze udowodnionym, zintegrowanym agentem poziomu 3. Najważniejszą luką funkcjonalną pozostaje brak dowodu, że trening i trwała poprawa odpowiedzi są częścią normalnego cyklu rozmowy. Przenośność ma już zaprojektowany bootstrap, ale wymaga testu po relokacji.

Ten raport nie oznacza, że testy opisane w nim zostały teraz wykonane dynamicznie. Wszystkie wnioski statyczne wynikają z odczytanych plików i wskazanych raportów Belzi.
