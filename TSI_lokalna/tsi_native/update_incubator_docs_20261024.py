"""Publish measured capabilities, keeping experiment details in history."""
from pathlib import Path
import json

W = Path(__file__).resolve().parent
D = W / 'publish-readmes-20261023/AI-SI-TSI'
R = W / 'incubator-20261024-v1'
deployed = json.loads((R/'deployment.json').read_text())['deployed']
assert deployed
readme = D/'README.md'
archive = D/'docs/archiwum/README_before_memory_incubator_2026-10-24.md'
archive.parent.mkdir(parents=True, exist_ok=True)
if not archive.exists(): archive.write_bytes(readme.read_bytes())
report_name = 'docs/INKUBATOR_PAMIECI_TSI_2026-10-24.md'
report = '''# Pamięć TSI — stan 24 października 2026

## Aplikacja

Do istniejącego panelu TSI podłączono inkubator pamięci. Wagi działającego modelu pozostały te same; dużego modelu badawczego nie podstawiono przy tej operacji. Pamięć jest lokalna i rozdzielona według profili przeglądarki. Nowa rozmowa zmienia historię bieżącego dialogu, zachowując zapisane informacje.

Zapis obejmuje źródło użytkownika, temat, pochodzenie oraz stan informacji. Rozpoznana spójna wypowiedź użytkownika nie jest automatycznie uznawana za fakt o świecie. Nierozstrzygnięta treść może zostać przywołana jako dokładny cytat. Odpowiedzi modelu nie są w tym trybie obserwacjami do zapisu.

Początkowy limit wynosi 10 000 wpisów i 64 MiB treści; może rosnąć do 200 000 wpisów i 1 GiB treści. To limity logiczne, bez rezerwowania od razu takiej przestrzeni. Fizyczna baza z indeksami zajmuje dodatkowe miejsce. Po osiągnięciu limitu nie nadpisuje się po cichu starszych źródeł.

Tematy mają powiązania przez wspólne obiekty. Dostępne są wybór kontekstu, uśpienie i zamknięcie tematu, jawne rozstrzyganie sprzeczności, cofanie jednej lub dwóch decyzji, pauza zapisu i odczytu, eksport oraz potwierdzane wyczyszczenie. Wątpliwość dotycząca kontekstu powoduje pytanie do użytkownika. Zamknięty temat wymaga ponownego otwarcia.

## Sprawdziany na danych przykładowych

| Zakres | Wynik |
|---|---:|
| Zapis, trwałość, profile, konflikty, cofanie, rozmiar i równoległe zapisy | 18/18 |
| Trzy informacje przywołane po nowej rozmowie w aplikacji | 3/3 |
| Integracja HTTP: nowa rozmowa, pamięć, korekty, pauza, tematy i ochrona żądań | 20/20 |
| Powtarzane pytania po nowej rozmowie: przed / po | 0/15 → 15/15 |
| Wyszukiwanie w bazie 50 000 przykładowych wpisów | 60/60 |

Trzy informacje dotyczyły kolorów plecaków i położenia klucza. To ograniczona próba przywoływania podanych źródeł, nie sprawdzian dowolnej rozmowy.

## Czasy odpowiedzi

Pełne lokalne żądanie HTTP, 15 próbek na wariant: mediana **207,872 → 214,525 ms**, p95 **248,870 → 403,770 ms**. Obejmuje aplikację, JSON i lokalne połączenie; bez renderowania przeglądarki. W tej próbie poprawił się dostęp do informacji, a pełna odpowiedź nie przyspieszyła. Przy tak małej liczbie próbek p95 jest bardzo wrażliwe na pojedyncze opóźnienie.

Samo wyszukiwanie w niezmienionej bazie 50 000 wpisów, 60 zapytań: mediana **1066,448 → 14,206 ms**, p95 **1771,614 → 61,333 ms**. Poprawka wybiera najpierw rzadsze słowa z indeksu. Ten pomiar nie obejmuje analizy językowej, generowania ani HTTP.

## Osobny trening językowy

Wytrenowano czytnik ról czasowych i dopasowano do niego oba enkodery, pamięć H512 oraz generator. Sześć macierzy reguł pozostało bez zmian. Pytania wymagające wcześniejszej informacji: **5/12 → 7/12**. Próby stanu i zakresu danych: **28/28**. Chronione odpowiedzi: **56/56**. W rozmowach dwóch i trzech tur wynik ścisłego porównania wyniósł **7/8**; w pozostałym przypadku odpowiedź była krótsza i zachowała sens. Tych wyników nie należy sumować.

Wybrany wspólny zapis badawczy: **23 542 811 parametrów**, około **94,67 MB**. Osobny czytnik i środowisko wykonawcze nie są w tej liczbie uwzględnione. Model nie osiągnął wymaganego poziomu swobodnej rozmowy. Pamięć źródeł w aplikacji jest odrębna od tego treningu.

## Odniesienia i dalsza integracja

Przyjęto duże archiwum oraz niewielką porcję źródeł dobieraną do pytania. Tematy nie są odizolowanymi silosami. Obecny odczyt korzysta z indeksu tekstowego, odmiany słów i jawnych relacji; nie wdrożono tu wyszukiwania przez wektory semantyczne.

Punkty odniesienia: [MemGPT](https://arxiv.org/abs/2310.08560), [bloki pamięci Letta](https://docs.letta.com/v1-sdk/memory/memory-blocks), [pamięć LangGraph](https://docs.langchain.com/oss/python/concepts/memory), [LongMemEval](https://arxiv.org/abs/2410.10813), [zarządzanie kontekstem Anthropic](https://www.anthropic.com/engineering/effective-context-engineering-for-ai-agents).

Adaptacja nowej pamięci do MUZ i walidatora jest kolejnym etapem. Docelowo walidator ma prowadzić naukę z podpowiedziami i kontrolą kroków; samo podłączenie pamięci nie stanowi potwierdzenia tej umiejętności. Osobne README zostaną zaktualizowane po testach integracji. Automatyczne uczenie wag z internetu pozostaje wyłączone.
'''
(D/report_name).write_text(report, encoding='utf-8')
text='''# AI-SI-TSI — lokalny asystent TSI

**Stan: 24 października 2026.** TSI łączy własne modele, macierze językowe, pamięć źródeł i narzędzia obliczeniowe. Pracuje lokalnie. Repozytorium zawiera dokumentację; kod, wagi i dokumenty użytkownika pozostają lokalnie.

## Co obecnie potrafi

| Obszar | Możliwości |
|---|---|
| Tekst i rozmowa | Pytania do podanej treści, skróty, listy, wiadomości i obsługiwane korekty |
| Dokumenty | Wklejanie treści oraz TXT, MD, CSV, PDF, DOCX i DOC; do 10 plików, 8 MB na plik i 32 MB łącznie; DOC wymaga Worda, skany OCR |
| Słownik offline | 114 215 haseł, 125 720 wpisów, 1 437 842 powiązania form odmiany; znaczenia, przykłady i źródła |
| Pamięć | Notatki, źródła oraz nowy inkubator: trwałość między rozmowami, tematy, powiązania, konflikty, cofanie, pauza i eksport |
| Matematyka | Działania, równania, pochodne, całki, macierze i wykresy przez narzędzia obliczeniowe |
| Logika | Dziewięć bramek T/F/U, nawiasy, symbole i kroki; formalne wyrażenia w poleceniach PL/EN |
| Sygnały | Serie liczbowe JSON, wykresy i uczona ocena wybranych trendów, anomalii i okresowości |
| Obsługa | PL/EN, Enter wysyła, Shift+Enter dodaje wiersz, nowa rozmowa, pomoc i przykłady |

## Najnowsza zmiana — inkubator pamięci

**Podłączony do lokalnej aplikacji TSI.** Panel „Inkubator pamięci” znajduje się na istniejącej stronie. Nowa rozmowa zachowuje zapisane informacje. Przy sprzeczności lub niejasnym temacie TSI prosi o wybór kontekstu. Można zamknąć temat, cofnąć jedną lub dwie decyzje oraz zatrzymać korzystanie z pamięci.

Bufor rośnie zależnie od wejścia i liczby zapisów: **10 000 → 200 000 wpisów**, **64 MiB → 1 GiB treści**. To limity treści, nie rozmiar całej bazy. Zapis nie uruchamia treningu wag.

Sprawdziany: **18/18** pamięci, **20/20** integracji HTTP, **15/15** przywołań trzech informacji po nowej rozmowie. Mediana pełnej odpowiedzi: **208 ms wcześniej, 215 ms po zmianie** — 15 próbek na wariant. Sam odczyt bazy 50 000 wpisów: **1066 → 14 ms**, 60 zapytań. [Zakres i wyniki](docs/INKUBATOR_PAMIECI_TSI_2026-10-24.md).

## Model i rozmiar

| Zakres | Aktualny stan |
|---|---|
| Wagi działającej aplikacji | Zachowane przy podłączeniu pamięci; inkubator nie zastępuje modelu |
| Rozwijany wspólny model językowy | Dwa enkodery z H512 oraz dekoder transformera; **23 542 811 parametrów**, około **94,67 MB** zapisu wag |
| Kontrola ostatniego treningu | Chronione odpowiedzi **56/56**; pytania o wcześniejsze informacje **5/12 → 7/12** |
| Katalog aplikacji z kodem i danymi | Ostatni pomiar z 23 października: **1 989,89 MB**, bez środowiska Pythona, treningów i kopii |

Rozmiar modelu nie jest rozmiarem kompletnego portable. Dużego modelu badawczego nie podmieniono w panelu ani portable w ramach tej zmiany. Swobodna rozmowa **nie osiągnęła wymaganego poziomu**. Internetowa pętla uczenia wag pozostaje wyłączona. [Dokładny wcześniejszy pomiar katalogu](docs/POMIAR_TSI_2026-10-23.json).

Adaptacja nowej pamięci do **MUZ i walidatora** jest następnym etapem. Ich dokumentacja zostanie zaktualizowana po podłączeniu i sprawdzianach. W walidatorze rozwijana będzie rola nauczyciela: wskazówki, kontrola kroków i ćwiczenia dobierane do błędów.

## Jak korzystać

Uruchom **URUCHOM_TSI.bat** i otwórz `http://127.0.0.1:8791/`. Aplikację zatrzymuje **ZATRZYMAJ_TSI.bat**.

| Przykład | Zastosowanie |
|---|---|
| `Przeczytaj: Anna daje książkę Markowi.` | Dodanie źródła |
| `Komu Anna daje książkę?` | Pytanie do źródła |
| `słownik: państwo` | Znaczenia offline |
| `Wyznacz pochodną i całkę: x^2` | Matematyka |
| `logika: NOT (T AND U) OR F` | Logika z krokami |
| `Ola ma niebieski plecak.` → nowa rozmowa → `Jaki kolor ma plecak Oli?` | Przywołanie zachowanego źródła |

## Podgląd

Poniższe zrzuty z 20 października pokazują wcześniejszy układ panelu, sprzed dodania inkubatora.

![Rozmowa TSI](https://raw.githubusercontent.com/jbackk-lang/AI-SI-TSI/main/docs/tsi-panel-2026-10-20.png)

![Dokumenty TSI](https://raw.githubusercontent.com/jbackk-lang/AI-SI-TSI/main/docs/tsi-documents-2026-10-20.png)

[Historia prac](HISTORIA_TSI.md) · [Pamięć i testy](docs/INKUBATOR_PAMIECI_TSI_2026-10-24.md) · [Walidator](https://github.com/jbackk-lang/TSI-math-validator-5) · [MUZ](https://github.com/jbackk-lang/TSI-MUZ)
'''
readme.write_text(text, encoding='utf-8')
history=D/'HISTORIA_TSI.md'
marker='## 2026-10-24 — inkubator pamięci i trening odczytu historii'
old=history.read_text(encoding='utf-8')
if marker not in old:
 history.write_text(old.rstrip()+'\n\n'+marker+'\n\n'+report.split('\n',1)[1]+'\n[README sprzed tej aktualizacji](docs/archiwum/README_before_memory_incubator_2026-10-24.md).\n',encoding='utf-8')
(W/'conversation-document-files.json').write_text(json.dumps(['README.md','HISTORIA_TSI.md',report_name,'docs/archiwum/'+archive.name],indent=2),encoding='utf-8')
for name in ['README.md','HISTORIA_TSI.md',report_name]:
 value=(D/name).read_text(encoding='utf-8')
 assert 'C:/Users/' not in value and 'C:\\Users\\' not in value
print('README, historia i raport pamięci zaktualizowane; brak prywatnych ścieżek.')
