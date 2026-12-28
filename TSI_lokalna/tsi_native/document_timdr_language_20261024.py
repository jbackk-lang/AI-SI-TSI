"""Document measured active generation control, with explicit reader scope."""
from pathlib import Path
import json
W=Path(__file__).resolve().parent;R=W/'timdr-language-20261024-v1'
D=W/'publish-readmes-20261023/AI-SI-TSI'
def read(name):return json.loads((R/name).read_text(encoding='utf-8'))
controlled=read('neural-controlled-probe.json');feedback=read('neural-probe.json')
dynamic=read('dynamic-generation.json');http=read('http-check.json');polish=read('polish-reader.json')
logic=json.loads((W/'logic-connection-20261024-v1/report.json').read_text(encoding='utf-8'))
assert controlled['summary']['held_out']['total']==16 and dynamic['verified']==6 and http['http_cases']==8
assert http['rows'][-3]['phrase_control']['active'] and http['rows'][-2]['phrase_control']['active']
public=dict(date='2026-10-24',method='Exploratory TIMDR language extension: semantic matrices, state transitions and constrained neural generation',
    control_cases=len(read('controls.json')),structure_cases=read('structure-controls.json')['passed'],
    dynamic_state_cases=read('dynamic-controls.json')['passed'],
    real_polish_reader_semantic_controls=polish['semantic_controls_total'],
    real_polish_reader_resolved=polish['semantic_controls_resolved'],
    real_polish_reader_unresolved=polish['unresolved_controls'],
    feedback_only=feedback['summary'],constrained_generation=controlled['summary'],
    dynamic_and_relational_generation=dict(total=dynamic['cases'],verified=dynamic['verified']),
    application_http=dict(cases=http['http_cases'],requests=http['requests'],answers_unchanged=http['answers_unchanged'],phrase_control_active=True),
    raw_regression_identical=logic['unrelated_identical'],raw_regression_total=logic['unrelated_total'],
    raw_decoder_logic_score='49/69',training_updates=0,weights_changed=False,
    internet_training=False,portable_updated=False,automatic_unknown_input_completion=False,
    checkpoint_sha256=controlled['checkpoint_sha256'],
    input_scope='Time trials use explicit event matrices; role/negation trials use existing Polish case/morphology reader. Unrestricted prose interpretation is not inferred from these scores.')
(D/'docs/TIMDR_JEZYK_TSI_2026-10-24.json').write_text(json.dumps(public,ensure_ascii=False,indent=2)+'\n',encoding='utf-8')
doc='''# TIMDR w języku TSI — 24 października 2026

Dodano aktywną kontrolę tworzenia odpowiedzi. Metoda porównuje znaczenie z macierzą źródła, a następnie może zawęzić dopuszczalne kontynuacje lub poszerzyć poszukiwanie kolejnej propozycji. Jest to badane rozszerzenie językowe TIMDR.

## Co działa

- **Role i negacja:** kontrola wykonawcy, odbiorcy, obiektu i przeczenia względem odczytanych ramek.
- **Dynamika:** stan początkowy → operacja → kolejny stan. Zachowywane są niezależne kopie stanów, role czasu, jednostki i pochodzenie zdarzeń. Zmiana jednej informacji nie nadpisuje innych.
- **Niepewność:** brak danych, niejednoznaczny odczyt lub sprzeczny warunek nie otrzymuje potwierdzenia poprawności.
- **Struktura i rytm:** zmiany długości zdań, powtórzenia, nawiasy i nietypowe serie interpunkcji. Liczby, wzory i długie słowa same w sobie nie są błędami.
- **Łączna ocena:** błąd znaczenia blokuje wysoką ocenę; przy nierozstrzygniętej semantyce wynik łączny pozostaje nieznany. Wynik stylistyczny jest osobną, nieskalibrowaną heurystyką, nie prawdopodobieństwem prawdy.

## TSI korzysta z metody podczas generowania

W aplikacji podłączono kontrolę do istniejącego uczonego generatora kolejności fraz. Sprawdza propozycję wobec macierzy; gdy pierwsze poszukiwanie nie daje poprawnego zdania, rozszerza zakres kolejnych propozycji. Każda musi zachować także przypadki, modyfikatory i warunki sprawdzane przez dotychczasowy czytnik. Wyniki kontroli są dostępne w danych odpowiedzi i śladzie generowania.

W badanym wspólnym modelu językowym kontroler może ograniczyć wybór tokenów do form zgodnych z macierzą. Sieć nadal oblicza oceny i wybiera emitowane tokeny. Kontroler sprawdza gotową odpowiedź ponownie; niezweryfikowana próba poprawy nie zastępuje wcześniejszej odpowiedzi. Wartości dozwolonej wypowiedzi pochodzą z jawnych danych, nie z etykiety testowej.

Przykład dynamiczny: początkowa godzina `10`, operacja `+2`, pytanie o stan po zmianie daje `12`, a pytanie o poprzedni stan — `10`. Przesunięcie `−2` daje `8`. Jawnie zanegowane działanie nie zmienia stanu, nieznane działanie pozostawia wynik nierozstrzygnięty, a niezgodność jednostek blokuje potwierdzenie.

## Wyniki

| Próba | Przed kontrolą | Z kontrolą |
|---|---:|---:|
| Nowe opisy zadań o czasie, z dostarczoną macierzą zdarzeń | 0/16 | **16/16** |
| Wybrane wcześniejsze zadania o czasie, bez podpowiedzi w poleceniu | 3/4 | **4/4** |
| Przesunięcia czasu oraz role i negacja — rzeczywiste generowanie | — | **6/6** |
| Wcześniejsze odpowiedzi poza przekierowaną logiką, ponowna kontrola | — | **105/105 identycznych** |
| Panel HTTP, kontrola porównawcza | — | **8/8 odpowiedzi zachowanych**, 16 żądań |

Sama informacja zwrotna „popraw błąd”, bez ograniczenia generowania macierzą, wcześniej dała **0/8** na części nowych zadań i zachowała **3/4** wcześniejszych. Aktywna kontrola generowania poprawiła wynik badanego systemu. Nie aktualizowano wag.

Dodatkowo przeszło **41 kontroli semantycznych i pętli poprawy**, **9 kontroli struktury** i **8 kontroli przejść stanu**. Rzeczywisty polski czytnik rozstrzygnął **5/7** prób semantycznych; dwie pozostały nierozstrzygnięte przez dotychczasową analizę przypadków. Są zachowane w raporcie jako brak do dalszego rozwoju.

## Zakres wdrożenia

Panel korzysta z kontroli uczonego generatora fraz i diagnostyki odpowiedzi. Ograniczanie tokenów dużego modelu oraz jawne macierze dynamiczne sprawdzono w środowisku badawczym. Nowych wag dużego modelu nie podmieniano w panelu, MUZ ani walidatorze. Portable nie przebudowano w tym etapie.

**Wynik 16/16 dotyczy generowania z poprawnie dostarczoną macierzą zdarzeń.** Swobodny odczyt dowolnego opisu oraz automatyczne ustalenie wszystkich jego znaczeń pozostają do rozwinięcia. Sam swobodny dekoder zachowuje dotychczasową ocenę logiki **49/69**; ogólna sprawność językowa nie osiągnęła wymaganego poziomu.
'''
(D/'docs/TIMDR_JEZYK_TSI_2026-10-24.md').write_text(doc,encoding='utf-8')
readme=D/'README.md';text=readme.read_text(encoding='utf-8')
marker='## TIMDR — aktywna kontrola języka'
section='''## TIMDR — aktywna kontrola języka

TSI wykorzystuje macierze znaczenia do kontrolowania propozycji uczonego generatora fraz. W badanym dużym modelu macierz steruje także dopuszczalnymi kontynuacjami podczas generowania. Dodano śledzenie stanów i zmian, ról, negacji, czasu oraz struktury wypowiedzi.

Z poprawnie dostarczoną macierzą zdarzeń nowe zadania czasowe: **0/16 → 16/16**; wybrane wcześniejsze: **3/4 → 4/4**. Próby dynamiki, ról i negacji: **6/6**. To wyniki systemu z kontrolą macierzową; wag swobodnego modelu nie zmieniano. Czytnik nadal ma nierozstrzygnięte przypadki. [Wdrożenie i dokładny zakres wyników](https://github.com/jbackk-lang/AI-SI-TSI/blob/main/docs/TIMDR_JEZYK_TSI_2026-10-24.md).

'''
if marker not in text:text=text.replace('## Połączenie logiki — aktualizacja 24 października',section+'## Połączenie logiki — aktualizacja 24 października')
readme.write_text(text,encoding='utf-8')
history=D/'HISTORIA_TSI.md';text=history.read_text(encoding='utf-8')
hm='## 2026-10-24 — TIMDR: kontrolowane generowanie i dynamika znaczenia'
if hm not in text:text+='\n\n'+hm+'\n\nDodano kontrolę macierzy znaczenia w uczonym generatorze fraz aplikacji oraz ograniczanie tokenów we wspólnym modelu badanym. Jawne zdarzenia tworzą kolejne stany bez nadpisywania historii. Wyniki: 0/16 → 16/16 na nowych zadaniach czasowych przy dostarczonych macierzach, 3/4 → 4/4 wcześniejszych, 6/6 dynamiki/ról/negacji, 105/105 zachowanych pozostałych odpowiedzi. Polski czytnik: 5/7 prób rozstrzygniętych, 2 nierozstrzygnięte. Bez treningu i podmiany wag, bez nowej portable. [Raport](https://github.com/jbackk-lang/AI-SI-TSI/blob/main/docs/TIMDR_JEZYK_TSI_2026-10-24.md).\n'
history.write_text(text,encoding='utf-8')
npath=W/'NEXT_TSI_STEP.json';n=json.loads(npath.read_text(encoding='utf-8'))
n['timdr_language_control']=public
n['next_language_step']='Improve event/role extraction into dynamic matrices; retain 2 unresolved case-reader controls. Train unrestricted generation separately, protect known answers. Do not claim constrained scores measure free-language ability.'
npath.write_text(json.dumps(n,ensure_ascii=False,indent=2)+'\n',encoding='utf-8')
(R/'public-summary.json').write_text(json.dumps(public,ensure_ascii=False,indent=2)+'\n',encoding='utf-8')
print(json.dumps({k:v for k,v in public.items() if k not in ('method','input_scope','checkpoint_sha256')},ensure_ascii=False))
