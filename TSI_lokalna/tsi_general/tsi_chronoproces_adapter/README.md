# TSI ↔ Chronoproces: minimalny adapter kontrolny (prototyp 0.1)

**Status:** lokalny prototyp badawczy, bez zmian w produkcyjnym TSI, bez wag sieci i bez zewnętrznej walidacji LRAT.

## Co robi

Sprawdza **ustalony** regulator obserwacyjno-pamięciowy w **skończonym, kompletnym** modelu z niedeterministycznymi przejściami. Regulator wybiera akcję z pary `(pamięć, bieżąca obserwacja)` i aktualizuje pamięć po otrzymaniu kolejnej obserwacji. Wszystkie możliwe przejścia traktowane są jako zachowania środowiska.

- `VERIFIED`: wszystkie osiągalne stany są bezpieczne i na każdej nieskończonej ścieżce w skończonym czasie osiągany jest stan wiedzy o jednolitej etykiecie diagnozy.
- `REJECTED`: znaleziono osiągalny stan niebezpieczny albo osiągalny cykl zbiorów przekonań bez pewnej diagnozy. To odrzuca **ten regulator**, nie wszystkie możliwe regulatory.
- `UNVERIFIED`: niepoprawny kontrakt lub przekroczony limit liczby stanów wiedzy.

Stan wiedzy jest dzielony według obserwacji początkowej; kolejne obserwacje filtrują następniki. Nie ma ukrytego dostępu regulatora do rzeczywistego stanu.

## Uruchomienie

```bash
python -m unittest -v
python adapter.py example.json
```

Wymagany wyłącznie Python 3.10+ (biblioteka standardowa). Nie wymaga GCC, WSL, PyTorch ani instalowania pakietów.

## Kontrakt

JSON `schema: tsi-chronoproces/0.1` definiuje: `states`, `actions`, `observations`, `initial`, `bad`, `labels`, `observation_map`, `transitions[state][action] -> [states]` i `controller` z `memory`, `initial_memory`, `action[memory][observation]`, `update[memory][next_observation]`.

## Granice

- Brak syntezy regulatora, certyfikacji wszystkich regulatorów k-memory, LRAT, proof-carrying control i testu produkcyjnego runtime TSI.
- Sprawdzenie jest wewnętrznym algorytmem enumeracyjnym; nie jest niezależnie formalnie zweryfikowanym checkerem.
- Etykiety `labels` opisują bieżący stan. Nie modelują niezmiennego pochodzenia, chyba że jest ono jawnie zakodowane w stanie.
- Nie weryfikuje zgodności modelu z rzeczywistym światem ani semantyki wyjścia modelu neuronowego.
- Po osiągnięciu pewnej diagnozy wymagana jest tylko diagnoza *w pewnym momencie*; nie jest wymagane, aby wiedza pozostała jednoznaczna na zawsze.

## Powiązanie z audytem

W Belzi `WorkflowRunner` i `MatrixCore` oferują typowane kontrakty oraz weryfikację kroków, ale ten pakiet nie jest jeszcze do nich podłączony. Integracja wymaga jawnego mapowania danych TSI do schematu i weryfikacji identyfikatora modelu, wersji oraz hashy manifestu.

## Etap 2 — bramka WorkflowRunner (prototyp 0.2)

`workflow_bridge.py` udostępnia `preflight(task)` i `guarded_run(task, runner)`.
`runner` jest **przekazanym przez wywołującego** obiektem funkcyjnym przyjmującym słownik planu. Nie importuje oryginalnego `WorkflowRunner` z prywatnego archiwum i nie modyfikuje Belzi.

Kontrakt `tsi-workflow-chronoproces/0.1` zawiera dokładnie: `schema`, `workflow` (niepusty słownik), `model` (kontrakt 0.1 z `adapter.py`), `model_id` i `model_revision` (niepuste napisy). Wynik zawiera SHA-256 kanonicznie zserializowanych JSON dla `workflow` i `model`, wersję checkera i szczegółowy wynik.

Przykład:

```python
from workflow_bridge import guarded_run
from test_workflow_bridge import task

result = guarded_run(task(), lambda workflow: {'accepted_steps': len(workflow['steps'])})
print(result['executed'], result['preflight']['status'])
```

Uruchomienie testów: `python -m unittest discover -v` (19 testów: 9 dotychczasowych i 10 nowych).

**Ważne ograniczenia bezpieczeństwa:**
- `VERIFIED` dotyczy wyłącznie abstrakcyjnego modelu i ustalonego regulatora, **nie** rzeczywistych efektów planu. Bramka nie dowodzi, że kroki `workflow` realizują akcje z modelu, ani że model odpowiada środowisku. Jest to brakujący kontrakt odwzorowania, który trzeba zrealizować przed użyciem do sterowania rzeczywistym systemem.
- `guarded_run` wywołuje przekazaną funkcję po `VERIFIED`; wywołujący musi osobno egzekwować autoryzację efektów, ograniczenia uprawnień i niezależne weryfikatory kroków.
- SHA-256 identyfikuje zawartość przekazanego obiektu; nie jest podpisem, atestacją pochodzenia ani dowodem integralności zewnętrznego manifestu.
- Nie wykonano testu produkcyjnego `WorkflowRunner` ani niezależnej walidacji LRAT. Żadne pliki ani wagi Belzi nie zostały zmienione.

## v0.4 — strict action binding (simulation only)

`action_binding.py` binds a **single** declared `read_only` workflow step to the
sole formal controller action. Unknown fields, multiple steps, side effects and
mismatches fail closed (`UNVERIFIED`). `simulated_bound_run` never calls the
real WorkflowRunner. The model/action/binding hashes provide audit linkage but
**do not prove that real code implements the abstract transitions**.

Example:

```python
from diagnostic_demo import task
from action_binding import simulated_bound_run
binding = {'schema': 'tsi-chronoproces-action-binding/0.1',
           'workflow_action': 'inspect', 'model_action': 'inspect', 'effect': 'read_only'}
print(simulated_bound_run(task('safe'), binding))
```

Test: `python -m unittest discover -p 'test_*.py'` (34/34).

Next gate: obtain the exact production `WorkflowRunner` implementation from
archived source, inspect step semantics, then create a reviewed wrapper with
independent tests. Do not use `guarded_run` from v0.2 as a production safety
boundary: it accepts an arbitrary callback and cannot prove effect correspondence.
