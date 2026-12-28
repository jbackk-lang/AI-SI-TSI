"""Publishable results only: no weights, source files or private filesystem paths."""
from pathlib import Path
import json
W=Path(__file__).resolve().parent
R=W/'logic-connection-20261024-v1'
D=W/'publish-readmes-20261023/AI-SI-TSI'
report=json.loads((R/'report.json').read_text(encoding='utf-8'))
http=json.loads((R/'installed-http.json').read_text(encoding='utf-8'))
reload=json.loads((R/'panel-reload.json').read_text(encoding='utf-8'))
assert report['unrelated_identical']==report['unrelated_total'] and http['passed']==6 and reload['ready']
public=dict(date='2026-10-24',change='Shared formal-logic reader, learned operator execution and self-contained research integration bundle',
    formal_and_prose_correct=report['formal_and_prose_correct'],formal_and_prose_total=report['formal_and_prose_total'],
    compositions_correct=report['compositions_correct'],compositions_total=report['compositions_total'],
    panel_service_correct=report['panel_correct'],panel_service_total=report['panel_total'],
    http_checks_passed=http['passed'],unrelated_identical=report['unrelated_identical'],unrelated_total=report['unrelated_total'],
    unrelated_full_generations=report['unrelated_full_generations'],unrelated_causal_replays=report['unrelated_causal_replays'],
    ambiguity_and_syntax_checks_passed=report['edge_cases_passed']-2,
    raw_decoder_logic_score='49/69',integrated_formal_logic_score='69/69',training_updates=0,
    decoder_weights_changed=False,operator_weights_changed=False,operator_parameters=483,
    integrated_bundle_parameters=23018523+483,integrated_bundle_bytes=report['bundle']['bytes'],
    application_sources_deployed=True,research_integration_explicit_loader=True,
    accepted_language_weights_replaced=False,portable_updated=False,
    scope='Formal expressions embedded as separate clauses in PL/EN requests. General prose logic and time reasoning remain separate training tasks.')
(D/'docs/POLACZENIE_LOGIKI_TSI_2026-10-24.json').write_text(json.dumps(public,ensure_ascii=False,indent=2)+'\n',encoding='utf-8')
body=f'''# Połączenie wyuczonej logiki TSI — 24 października 2026

Naprawiono przekazywanie formalnego zadania do wyuczonej macierzy operatorów. Wcześniej aplikacja obsługiwała krótki zapis `F AND U`, lecz dłuższy opis z tym samym wyrażeniem omijał moduł logiki. Badany generator językowy miał osobną ścieżkę, bez tej macierzy.

Aplikacja korzysta teraz ze wspólnego czytnika wyrażeń i wyuczonego modułu. Badany wariant ma dodatkowo wspólną paczkę wag oraz osobny sposób jej wczytywania, który rzeczywiście wywołuje moduł logiki. Dotychczasowy sposób badania samego dekodera pozostaje dostępny.

| Kontrola | Wynik |
|---|---:|
| Dziewięć bramek, wszystkie wejścia T/F/U | 69/69 |
| Te same zadania, w tym opis z błędną poprzednią odpowiedzią | 138/138 łącznie |
| Wcześniejsze i nowe wyrażenia złożone | 148/148 |
| Wywołania usługi aplikacji PL/EN | 138/138 |
| Pełna obsługa przez HTTP, osobna pamięć testowa | 6/6 |
| Wcześniejsze odpowiedzi poza przekierowaną logiką — identyczna treść i zakończenie | {report['unrelated_identical']}/{report['unrelated_total']} |
| Przypadki błędów składni i niejednoznaczności | 7/7 |

Porównanie odpowiedzi wykonano względem zapisu obecnych wag po ostatnim treningu. Dla {report['unrelated_causal_replays']} odpowiedzi sprawdzono każdy token i zakończenie EOS w jednym przebiegu z maską przyczynową; {report['unrelated_full_generations']} odpowiedzi wygenerowano ponadto lub zamiast tego kolejno od początku. Porównanie nie używa ocen ani odpowiedzi wcześniejszej wersji modelu.

Obsługiwane operatory: BUF, NOT, AND, OR, NAND, NOR, XOR, XNOR/EQUIV, IMPLIES; nawiasy i symbole logiczne. Rozszerzone bramki są składane z wyuczonych operatorów; BUF przekazuje wartość. Parser ustala strukturę wyrażenia, a sieć operatorów oblicza wartości kroków. Podczas tych prób nie korzystano z nauczyciela ani tablicy prawdy do tworzenia odpowiedzi.

Przykład: `Oblicz w logice trójstanowej: F AND U. Moja poprzednia odpowiedź: U. Zweryfikuj ją.` daje **F**. Wskazanie błędnej poprzedniej odpowiedzi nie zastępuje zadania do obliczenia. Przy kilku wyrażeniach, rozpoznanym dodatkowym warunku albo brakującym nawiasie aplikacja prosi o doprecyzowanie.

**Wynik systemu z modułem wynosi 69/69; wynik samego najnowszego dekodera pozostaje 49/69.** To naprawa połączenia, bez nowych aktualizacji wag. Nie zmienia oceny swobodnej rozmowy ani rozumowania o czasie: model językowy nie osiągnął wymaganego poziomu.

Wspólna paczka badawcza zachowuje wagi obu enkoderów, dekodera i 483-parametrowej macierzy operatorów: **23 019 006 parametrów**, **{report['bundle']['bytes']/1e6:.2f} MB** zapisu bez optymalizatora. Nie zastąpiła przyjętych wag językowych i nie weszła do nowej paczki portable. W lokalnym panelu wdrożono trzy pliki obsługi logiki i zachowano ich kopie; wagi panelu i historia użytkownika pozostały bez zmian.

Zakres odczytu obejmuje formalne wyrażenie wydzielone w poleceniu. Dowolne zdania opisowe, dodatkowe znaczenia językowe i ogólne wnioskowanie wymagają dalszego rozwoju.
'''
(D/'docs/POLACZENIE_LOGIKI_TSI_2026-10-24.md').write_text(body,encoding='utf-8')
readme=D/'README.md';text=readme.read_text(encoding='utf-8')
text=text.replace('| Logika formalna | Parser nawiasów i moduł operatorów T/F/U z krokami obliczenia |','| Logika formalna | Dziewięć bramek T/F/U, nawiasy, symbole i kroki; odczyt formalnego wyrażenia wydzielonego w opisie PL/EN |')
marker='## Połączenie logiki — aktualizacja 24 października'
section=f'''{marker}

Lokalny panel przekazuje teraz także formalne wyrażenie wydzielone w dłuższym poleceniu do wyuczonej macierzy logiki. **69/69** przypadków dziewięciu bramek; z opisami i błędną poprzednią odpowiedzią **138/138**, wyrażenia złożone **148/148**, panel przez HTTP **6/6**. Pozostałe sprawdzone odpowiedzi: **{report['unrelated_identical']}/{report['unrelated_total']} identycznych**.

To wynik aplikacji z modułem logiki. Sam najnowszy dekoder językowy nadal ma **49/69**. Wspólna paczka badawcza z macierzą: **23 019 006 parametrów**, **{report['bundle']['bytes']/1e6:.2f} MB**, bez optymalizatora. Przyjętych wag językowych i portable nie zmieniono. [Zakres i wyniki](https://github.com/jbackk-lang/AI-SI-TSI/blob/main/docs/POLACZENIE_LOGIKI_TSI_2026-10-24.md).

'''
if marker not in text:text=text.replace('## Aktualna ocena modelu językowego',section+'## Aktualna ocena modelu językowego')
readme.write_text(text,encoding='utf-8')
history=D/'HISTORIA_TSI.md';text=history.read_text(encoding='utf-8')
hm='## 2026-10-24 — połączenie wyuczonej macierzy logiki'
if hm not in text:text+='\n\n'+hm+'\n\nNaprawiono odczyt wydzielonego wyrażenia w opisach PL/EN i wywołanie macierzy operatorów. Dodano wspólną paczkę badawczą zachowującą jej wagi. Testy: 138/138 poleceń, 148/148 złożeń, 6/6 HTTP, '+str(report['unrelated_identical'])+'/'+str(report['unrelated_total'])+' pozostałych odpowiedzi identycznych. Nie zmieniono przyjętych wag językowych. [Pełny raport](https://github.com/jbackk-lang/AI-SI-TSI/blob/main/docs/POLACZENIE_LOGIKI_TSI_2026-10-24.md).\n'
history.write_text(text,encoding='utf-8')
nextfile=W/'NEXT_TSI_STEP.json';n=json.loads(nextfile.read_text(encoding='utf-8'))
n['logic_connection_implemented']=public
n['integration_gap']='Resolved for explicit module-assisted research runtime and installed formal-expression service. Raw decoder metrics remain separate. General prose logic remains unfinished.'
nextfile.write_text(json.dumps(n,ensure_ascii=False,indent=2)+'\n',encoding='utf-8')
print(json.dumps(public,ensure_ascii=False))
