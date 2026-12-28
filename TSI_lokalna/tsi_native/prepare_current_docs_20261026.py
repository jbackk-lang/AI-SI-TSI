"""Prepare public current-state documentation, preserving earlier README/history."""
import hashlib,json,re
from pathlib import Path
W=Path(__file__).resolve().parent;P=W/'publish-readmes-20261023/AI-SI-TSI'
active=json.loads((W/'JOINT_DIALOGUE_ACTIVE_20261026.json').read_text(encoding='utf-8'))
run=W/active['run'];control=run/'progress.json'
if not control.exists():control=W/'integrated-joint-20261026-v2/progress.json'
progress=json.loads(control.read_text(encoding='utf-8'))
integration=json.loads((W/'integrated-evidence-20261026-v1/integration-check.json').read_text(encoding='utf-8'))
formal=json.loads((W/'mandatory-logic-check-20261026.json').read_text(encoding='utf-8'))
manifest=json.loads((W/'EVIDENCE_GENERATOR_FOR_TESTS.json').read_text(encoding='utf-8-sig'))
checkpoint=W/manifest['checkpoint']
assert hashlib.sha256(checkpoint.read_bytes()).hexdigest()==manifest['sha256']
parameters=integration['parameters'];checkpoint_MB=checkpoint.stat().st_size/1e6
working_MB=(control.parent/'latest-training.pt').stat().st_size/1e6
logic=progress['logic'];roles=progress['prior_roles_retained'];language=progress['language_retained']
old=P/'README.md';archive=P/'docs/archiwum/README_przed_integracja_2026-10-26.md'
archive.parent.mkdir(exist_ok=True,parents=True)
if not archive.exists():
    archived=old.read_text(encoding='utf-8-sig')
    archived=re.sub(r'\]\((?!https?://|#)([^)]+)\)',lambda m:'](https://github.com/jbackk-lang/AI-SI-TSI/blob/main/'+m[1]+')',archived)
    archive.write_text(archived,encoding='utf-8')

readme=f'''# AI-SI-TSI — lokalny asystent TSI

**Stan: 26 października 2026.** Własny model TSI, słownik, pamięć i narzędzia do pracy z tekstem, dokumentami oraz obliczeniami. Repozytorium publikuje dokumentację. Kod, wagi i dokumenty użytkownika pozostają lokalnie.

## Co działa w aplikacji

| Obszar | Możliwości |
|---|---|
| Tekst | Pytania do podanej treści, skróty, listy, wiadomości i obsługiwane korekty |
| Dokumenty | Wklejanie treści, TXT, MD, CSV, PDF, DOCX i DOC; do 10 plików, 8 MB na plik i 32 MB łącznie; DOC wymaga Worda, skany OCR |
| Słownik offline | 114 215 haseł i 172 772 znaczenia, formy odmiany, źródła, pytania do definicji i wyjaśnianie nowych słów |
| Pamięć | Notatki i źródła między rozmowami, tematy, konflikty, cofanie decyzji oraz eksport |
| Matematyka | Działania, równania, pochodne, całki, macierze i wykresy przez narzędzia obliczeniowe |
| Sygnały | Serie liczbowe, wykresy oraz uczona ocena wybranych trendów, anomalii i okresowości |
| Obsługa | PL/EN, Enter wysyła, Shift+Enter dodaje wiersz, nowa rozmowa, pomoc i przykłady |

Uruchomienie lokalnej instalacji: **URUCHOM_TSI.bat**, panel `http://127.0.0.1:8791/`; zatrzymanie: **ZATRZYMAJ_TSI.bat**. Przykłady: `Przeczytaj: …`, `Streść: …`, `słownik: państwo`, `logika: NOT (T AND U) OR F`.

## Aktualny model i nauka

**Połączono oba oryginalne enkodery, obie pamięci H512, czytnik i nowy dekoder z kopiowaniem informacji ze źródła.** Uczą się wspólnie i są zapisywane w jednym pliku modelu. Zachowano słownik odmiany i chronione macierze reguł. Rozmowa jest rozwijana na własnych wagach TSI.

| Ostatnia zakończona kontrola wag roboczych | Wynik |
|---|---:|
| Logika: bramki, negacja, zakres zdania i niewiadome | **{logic['correct']}/{logic['total']}**, początkowo 0/{logic['total']} |
| Zachowane wcześniejsze odczyty | **{roles}/145** |
| Zachowane sprawdzane odpowiedzi językowe | **{language}/39** |
| Niezmienione chronione macierze reguł | **6/6** |

**Swobodna rozmowa nie osiągnęła wymaganego poziomu.** Wynik wag roboczych nie oznacza ich przyjęcia: najlepsza sprawdzona wersja jest zachowywana osobno. Nowego modelu nie podmieniono w głównym panelu, MUZ, walidatorze ani istniejących portable.

Nauka pracuje lokalnie w kolejnych rundach, ze wznowieniem wag, optymalizatora i kolejki danych. Kontynuacje dodają **3-sekundową pauzę co 10 aktualizacji i dwie powtórki z czterokrotnie mniejszym krokiem**. Poważna regresja lub błąd przerywa ciągłą pracę. Podgląd: **PODGLAD_TRENINGU_TSI.bat**; zatrzymanie całej pętli: **ZATRZYMAJ_CIAGLY_TRENING_TSI.bat**. Zwykła rozmowa nie uruchamia samoczynnie treningu.

Materiał: 25 505 przygotowanych zadań do odczytu tekstów oraz 328 lekcji logiki; osobno 312 kontroli innych sformułowań i 125 odłożonych przypadków logicznych. Pracujemy na CPU. Ostatnie tempo wynosiło około 39–42 s na aktualizację, z dodatkowym czasem ocen i zapisu.

## Logika i zakres czujnika

W lokalnej wersji testowej formalne obliczenia obowiązkowo korzystają z zamrożonego uczonego modułu operatorów TSI. **Tryb dwustanowy: T/F. Tryb trójstanowy: T/F/U, silna logika Kleene’a.** U nie jest automatycznie zamieniane na F.

| Kontrola modułu operatorów | Wynik |
|---|---:|
| Działania trójstanowe | **78/78** |
| Niewiadomy argument — trójstanowo | **132/132** |
| Działania dwustanowe | **36/36** |
| Niewiadomy argument — dwustanowo | **60/60** |

Zadania odwrotne rozróżniają jedną możliwość, kilka możliwości i brak rozwiązania. Przykład: `X AND F = F` dopuszcza {{T,F}} w dwustanowej oraz {{T,F,U}} w trójstanowej.

Czujnik podaje **zakres, tryb, wywołane operatory i zgodność wyniku**. Potwierdza formalne obliczenie; sprzeczna zgłoszona wartość jest błędem, a nierozpoznane znaczenie pozostaje niepotwierdzone. Te wyniki modułu operatorów są odrębne od wyników generatora. Kontrola dowolnej swobodnej wypowiedzi nie jest ukończona.

## Wielkość na dysku

MB = 1 000 000 B. Poniższe zakresy częściowo się zawierają.

| Składnik | Rozmiar |
|---|---:|
| Aktualny zintegrowany model | **{parameters:,} parametrów** |
| Same parametry przy zapisie FP32 | około **{parameters*4/1e6:.2f} MB** |
| Sprawdzony wspólny plik modelu, z metadanymi odtworzenia | **{checkpoint_MB:.2f} MB** |
| Zapis roboczy z optymalizatorem, ostatni pomiar | **{working_MB:.2f} MB** |
| Aplikacja z kodem i danymi — pomiar z 25 października | **2 239,85 MB**, bez środowiska Pythona, treningów i kopii |

Rozmiar pliku modelu nie jest rozmiarem kompletnego portable. Portable z nową integracją nie zostało w tej rundzie przygotowane. [Zakres pomiaru aplikacji](docs/POMIAR_APLIKACJI_2026-10-25.json).

## Podgląd panelu

Zrzuty z 20 października pokazują panel aplikacji; nie przedstawiają nowego treningu.

![Rozmowa TSI](https://raw.githubusercontent.com/jbackk-lang/AI-SI-TSI/main/docs/tsi-panel-2026-10-20.png)

![Dokumenty TSI](https://raw.githubusercontent.com/jbackk-lang/AI-SI-TSI/main/docs/tsi-documents-2026-10-20.png)

[Historia i archiwum](HISTORIA_TSI.md) · [Uczestnicy projektu](CONTRIBUTORS.md) · [Walidator](https://github.com/jbackk-lang/TSI-math-validator-5) · [MUZ](https://github.com/jbackk-lang/TSI-MUZ)
'''
readme=readme.replace(f'{parameters:,}',f'{parameters:,}'.replace(',',' '))
(P/'README.md').write_text(readme,encoding='utf-8')
history=P/'HISTORIA_TSI.md'
marker='## 26 października 2026 — wspólny model, logika i ciągły trening'
section=f'''

{marker}

Poprzedni główny opis zachowano w [archiwum README](docs/archiwum/README_przed_integracja_2026-10-26.md). Główny README opisuje bieżące możliwości, wyniki, uruchomienie oraz rozmiary.

Przebudowano połączenie odczytu z odpowiedzią. Nowy dekoder otrzymuje miękkie wskazanie źródła, uwagę nad jego reprezentacjami i uczoną bramkę kopiowania. Następnie do tego samego dekodera podłączono oba oryginalne enkodery wraz z H512. Zachowano wcześniejsze nauczone parametry; przeniesiono 89 istniejących stanów parametrów optymalizatora oraz kolejkę danych i losowość. Nowe połączenie otrzymało własne stany optymalizatora.

Sprawdzono rzeczywisty przepływ gradientów i aktualizację wag obu enkoderów, obu H512, czytnika i dekodera. W każdym H512 zmieniło się osiem sprawdzanych tensorów. Próbę aktualizacji cofnięto przed zapisaniem punktu startowego. Chronione sześć macierzy pozostało bez zmian, a ponowne odtworzenie modelu dało identyczne logity. Zintegrowana wersja odniesienia zachowała wszystkie 23 wcześniej poprawne odpowiedzi nowego dekodera.

Pierwszy generator po przebudowie osiągał 11/72 na zestawie rozwojowym, wyłącznie w części relacyjnej; na rzeczywistych tekstach nie dawał wtedy poprawnych odpowiedzi. Wspólny trening czytnika i dekodera dał 22/72 z regresją dawnych odczytów. Po przywróceniu czytnika i zachowaniu nowego dekodera sprawdzono 23/72: 15/24 relacje i 8/48 teksty, przy czym te osiem dotyczyło rozpoznania braku danych. Nie uzyskano wtedy poprawnych pozytywnych odpowiedzi do tych tekstów.

Po połączeniu pełnego układu ostatnia zakończona kontrola wag roboczych dała {logic['correct']}/{logic['total']} w logice, {roles}/145 dawnych odczytów i {language}/39 odpowiedzi. Wynik ten nie zastąpił automatycznie wersji odniesienia. Przykładowa zakończona runda pełnego układu wykonała 49 aktualizacji w limicie 30 minut nauki; razem z oceną końcową zajęła około 45 minut. Kolejne wznowienia zachowują optymalizator. Oceny niezmienionego modelu odniesienia mogą być użyte ponownie wyłącznie po sprawdzeniu dokładnej równości wag i materiału.

Dodano lekcje bramek T/F/U, negacji, zakresu otwarć „tak”, „nie”, „nie wiem”, wyrażeń złożonych i niewiadomych argumentów. Materiał krzyżuje otwarcia zdań ze wszystkimi wartościami logicznymi. Tryby dwustanowy i trójstanowy mają jawnie różne dziedziny. Sprawdzony moduł operatorów osiągnął 78/78 działań i 132/132 zadań odwrotnych trójstanowych oraz 36/36 i 60/60 dwustanowych. Odmówiono zamiany U na F w dwustanowej. Wyniki te dotyczą tego modułu, nie surowych wypowiedzi nowego generatora.

Czujnik zapisuje zakres formalnego obliczenia, tryb, liczbę wywołań i ślad operatorów. Odróżnia potwierdzenie, sprzeczność i brak rozstrzygnięcia. Dla treningu całego modelu dodatkowo kontroluje gradienty obu enkoderów i H512 oraz niezmienność reguł. Roboczego modułu weryfikacji dowolnych zdań nie włączono; jego interpretacja nie została sprawdzona.

Na prośbę właściciela uruchomiono sterowanie ciągłymi rundami z zachowaniem najlepszej sprawdzonej wersji. Kontynuacje: krótkie pauzy co 10 aktualizacji oraz dwie powtórki z czterokrotnie niższym krokiem. STOP zatrzymuje kolejne rundy; poważna regresja, błąd lub brak potrzebnego zapisu kończy pętlę. Model nie uczy się na własnych niezweryfikowanych odpowiedziach i w tej pętli nie pobiera nowych treści z internetu.

Samodzielna swobodna rozmowa nie osiągnęła wymaganego poziomu. Panel, MUZ, walidator i istniejące portable nie otrzymały tych nowych wag. Historyczne pomiary pozostały w swoich dokumentach. Dane rzeczywistych zadań pochodzą z [CLARIN-PL/PoQuAD](https://huggingface.co/datasets/clarin-pl/poquad), CC BY 4.0.
'''
text=history.read_text(encoding='utf-8-sig')
if marker not in text:history.write_text(text.rstrip()+section+'\n',encoding='utf-8')
(P/'CONTRIBUTORS.md').write_text('''# Uczestnicy projektu

| Uczestnik | Wkład |
|---|---|
| Jacek Kielich — [jbackk-lang](https://github.com/jbackk-lang) | Autor projektu, koncepcja TSI, kierunki rozwoju i ocena działania |
| Claude — Anthropic | Asysta AI przy wcześniejszych pracach nad projektem |
| OpenAI Codex | Asysta AI: implementacja, integracja enkoderów i pamięci, trening, testy oraz dokumentacja |

Prace asystentów AI są prowadzone pod kierunkiem właściciela projektu. Automatyczna lista Contributors na GitHubie wynika z historii autorów commitów.
''',encoding='utf-8')
snapshot=dict(date='2026-10-26',parameters=parameters,FP32_parameter_bytes=parameters*4,verified_checkpoint_bytes=checkpoint.stat().st_size,working_checkpoint_bytes=(control.parent/'latest-training.pt').stat().st_size,working_logic=logic,old_reader_retained=roles,old_reader_total=145,old_language_retained=language,old_language_total=39,frozen_rule_matrices_unchanged=6,formal_logic_checks={k:v for k,v in formal.items() if k not in ('outputs','neural_operator_sha256')},production_changed=False,code_or_weights_published=False)
(P/'docs/STAN_TSI_2026-10-26.json').write_text(json.dumps(snapshot,ensure_ascii=False,indent=2),encoding='utf-8')
files=['README.md','HISTORIA_TSI.md','CONTRIBUTORS.md','docs/archiwum/README_przed_integracja_2026-10-26.md','docs/STAN_TSI_2026-10-26.json']
for filename in files:
    content=(P/filename).read_text(encoding='utf-8')
    assert not re.search(r'(?i)(?:(?<![a-z0-9])[a-z]:[\\/]|file://|/Users/|/home/)',content),filename
    if filename.endswith('.md'):
        for target in re.findall(r'\]\(([^)]+)\)',content):
            if not target.startswith(('http:','https:','#')):assert (P/filename).parent.joinpath(target).exists(),(filename,target)
(W/'PUBLICATION_FILES_20261026.json').write_text(json.dumps(files,indent=2),encoding='utf-8')
print(json.dumps(dict(prepared=files,private_paths_found=False,parameters=parameters,working_logic=logic['correct'],working_logic_total=logic['total']),ensure_ascii=False))
