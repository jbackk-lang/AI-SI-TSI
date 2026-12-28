# TSI–Chronoproces: demonstrator diagnostyczny v0.3

## Cel
Pokazać działanie bramki na **sztucznym, czterostanowym modelu** diagnostyki pompy. To nie jest model rzeczywistej pompy ani podłączenie do produkcyjnego `WorkflowRunner` TSI.

## Model
Początkowo pompa może być `normal` albo `fault`. Oba stany dają obserwację `unknown`. Jedyna akcja `inspect` prowadzi do `checked_normal` lub `checked_fault`. Warianty różnią się wyłącznie opisem ryzyka lub obserwacji.

- `safe`: po inspekcji obserwacje `ok` i `alarm` odróżniają stany; żaden stan nie jest oznaczony jako niebezpieczny.
- `unsafe`: stan `checked_fault` jest oznaczony jako niebezpieczny; istnieje ścieżka jego osiągnięcia.
- `uninformative`: oba stany po inspekcji dają `ok`; diagnoza nigdy nie staje się pewna.

## Porównanie
Bazowa strategia **zdefiniowana tylko na potrzeby demonstratora** zawsze dopuszcza plan. Bramkę oceniamy na tych samych trzech przypadkach. Liczba dopuszczeń niebezpiecznych: baseline 1/1, bramka 0/1; dopuszczenie planu bez gwarancji diagnozy: baseline 1/1, bramka 0/1; poprawne dopuszczenie wariantu bezpiecznego: obie strategie 1/1.

To są **wyniki trzech ręcznie skonstruowanych przypadków**, nie statystyka rzeczywistych błędów TSI ani skuteczność modelu na danych eksploatacyjnych.

## Kluczowe ograniczenia
- Bramka sprawdza zadeklarowany model, nie rzeczywistą pompę.
- `VERIFIED` znaczy jedynie, że dla skończonego modelu i ustalonego kontrolera nie osiągamy `bad` i w końcu uzyskujemy pewną diagnozę.
- `WorkflowRunner` z Belzi według archiwalnego audytu wykonuje wyłącznie efekty `read_only`; nie ma podstaw do twierdzenia, że steruje pompą.
- Wykonawca w demonstratorze to wyłącznie funkcja zapisująca wywołania i zwracająca `SIMULATED_ONLY`.
- Nie dowiedziono zgodności formalnej akcji `inspect` z rzeczywistym narzędziem TSI.
- Nie ma niezależnej walidacji certyfikatów LRAT ani integracji pełnej aplikacji.

## Uruchomienie
Z katalogu pakietu: `python -m unittest discover -p 'test_*.py' -v` i `python diagnostic_demo.py`. Wymagana jest tylko standardowa biblioteka Pythona.

## Następny punkt kontrolny
Uzyskać rzeczywisty kontrakt wejściowy `WorkflowRunner` z archiwum źródłowego Belzi, zmapować jego akcje i identyfikatory weryfikatorów na formalne przejścia, a następnie uruchomić testy integracyjne w izolowanej kopii. Do tego czasu bramka jest demonstratorem, nie produkcyjnym mechanizmem bezpieczeństwa.
