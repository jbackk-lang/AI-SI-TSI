# TSI — działający wykonawca programów wektorowych

Obsługuje jawne wektory po 96 liczb i listę kroków. Wynik kroku może być wejściem następnego. Polecenie wybiera uczona sieć; wykonawca przekazuje jawnie wskazane dane.

Znane przykładowe polecenia:

- `please lengthen the first vector for me` — wyuczone wydłużenie 1,5 raza.
- `please shorten the first vector for me` — wyuczone skrócenie o połowę.
- `please add the two vectors for me`.
- `please subtract the second vector from the first for me`.
- `please average the two vectors for me`.
- `please shift the first vector cyclically by one position for me`.

Dla odwróconego odejmowania wybierz jawnie `task_context: difference_order`, np. `please subtract the first vector from the second vector for me`.

Gotowy przykład: `vector_workflow_example.json`. W katalogu repozytorium:

```powershell
& 'C:\Users\jback\Downloads\a\TIMDR-AI-Core\.venv\Scripts\python.exe' work/TSI/vector_workflow.py work/TSI/vector_workflow_example.json --output outputs/TSI_WEKTORY_PROGRAM_WYNIK.json
```

Wynik zawiera wektory oraz ślad wszystkich kroków. Obliczenia są przybliżeniami sieci, nie dokładnym kalkulatorem. Kategorie relacji są estymatami, zwłaszcza blisko równości długości i prostopadłości. Nieznane lub swobodne polecenie może zostać błędnie przypisane do jednej ze znanych operacji. Wykonawca nie jest ogólnym czatem i nie parsuje programu ze swobodnego tekstu.

Przykład wykonano: sumowanie → skrócenie → odwrócone odejmowanie. Wagi i aplikacja8791 zachowane bez zmian.

Dalsza nauka wymaga konkretnego zastosowania lub rzeczywistych brakujących poleceń. Zakończonych negatywnych prób nie należy powtarzać samym zwiększaniem epok lub szerokości.
