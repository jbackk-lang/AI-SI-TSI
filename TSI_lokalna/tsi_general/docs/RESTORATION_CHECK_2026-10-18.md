# Przywracanie funkcji — ponowienie dawnych zadań AI-SI — 18.10.2026

Known regression sample after restoration and separate auxiliary-head training. This is not a new independent generalization test. Original test files unchanged. Test memory is separate from real memory.

| Grupa | Próby | Zgodne | Brak obsługi / zatrzymane | Inny wynik |
|---|---:|---:|---:|---:|
| arithmetic | 4 | 4 | 0 | 0 |
| old_limits | 6 | 5 | 0 | 1 |
| scientific_raw_command | 12 | 12 | 0 | 0 |
| scientific_selected_math | 8 | 8 | 0 | 0 |
| polish_instructions | 2 | 2 | 0 | 0 |
| polish_guard | 3 | 3 | 0 | 0 |
| two_step | 3 | 3 | 0 | 0 |
| two_step_guard | 2 | 2 | 0 | 0 |
| graph_relations | 1 | 1 | 0 | 0 |
| coding | 1 | 1 | 0 | 0 |
| domain_policy | 1 | 1 | 0 | 0 |

Oryginalne testy narzędzi: 9/10, pominięte: 1. Testy importowały moduły nowego TSI, a nie moduły archiwalne.

Próby poleceń oraz warianty po wyborze działu są osobnymi warunkami wykonania; nie są niezależnymi zadaniami. Brak rozpoznania starego polecenia nie jest zaliczany jako poprawne wykonanie zadania. Zatrzymania są zaliczone tylko w grupach, które tego wymagały. Brakujących materiałów do zamrożonych testów dokumentów i dat nie odtwarzano i nie zaliczano.

Archiwum pozostało niezmienione. Użyto oddzielnej pamięci próbnej. Nie dokonano poprawek ani treningu podczas tej oceny. Pełne wejścia, oczekiwania i wyniki są w sąsiednim pliku JSON.
