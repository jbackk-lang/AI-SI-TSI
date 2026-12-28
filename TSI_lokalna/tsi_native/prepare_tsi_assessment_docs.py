"""Prepare documentation only, from completed and qualified model evaluations."""
from pathlib import Path
from collections import Counter
import hashlib
import json
import re

W = Path(__file__).resolve().parent
PUB = W / 'publish-readmes-20261023/AI-SI-TSI'
R = W / 'balanced-time-consolidation-20261023-v1'
BASE = 'https://github.com/jbackk-lang/AI-SI-TSI/blob/main/'


def load(path):
    return json.loads(path.read_text(encoding='utf-8'))


def pl(value):
    return f'{value:,.2f}'.replace(',', ' ').replace('.', ',')


registry = load(W / 'MODEL_FOR_NEXT_TESTS.json')
qualification = load(R / 'qualification.json')
report = load(R / 'report.json')
size = load(W / 'native-size-20261023.json')
app = load(W / 'application-size-20261023.json')
assert qualification['accepted_for_research'] and report['selected_step'] == 6
assert registry['accepted']['sha256'] == size['accepted_checkpoint_sha256']
assert hashlib.sha256((R / 'candidate.pt').read_bytes()).hexdigest() == registry['accepted']['sha256']
assert qualification['protected_48_correct'] == 48
assert qualification['prior_logic_46_retained'] == 46
logic = load(R / 'after-logic.json')
transfer = load(R / 'after-time-transfer.json')
logic_correct = sum(r['correct'] for r in logic)
transfer_correct = sum(r['correct'] for r in transfer)
assert logic_correct == 47 and len(logic) == 69
assert transfer_correct == 3 and len(transfer) == 16
state_total = Counter(r['answer'] for r in logic)
state_correct = Counter(r['answer'] for r in logic if r['correct'])
assert state_correct['F'] == 0

readme_path = PUB / 'README.md'
original = readme_path.read_text(encoding='utf-8-sig')
archive = PUB / 'docs/archiwum/README_przed_ocena_2026-10-23.md'
archive.parent.mkdir(parents=True, exist_ok=True)
if not archive.exists():
    archive.write_text(original, encoding='utf-8')

readme = f'''# AI-SI-TSI — lokalny asystent TSI

**Stan: 23 października 2026.** TSI łączy własne modele uczone, macierze językowe, pamięć źródeł i narzędzia obliczeniowe. Pracuje lokalnie, bez wag Bielika i Qwena.

Repozytorium publikuje dokumentację. Aktualny kod TSI, wagi i dokumenty użytkownika pozostają lokalnie.

## Co obsługuje aplikacja

| Obszar | Możliwości |
|---|---|
| Tekst | Odczyt podanej treści, pytania do źródła, skróty, listy, przygotowanie wiadomości i obsługiwane korekty tekstu |
| Dokumenty | Wklejanie treści oraz TXT, MD, CSV, PDF, DOCX i DOC; do 10 plików, 8 MB na plik i 32 MB łącznie; DOC korzysta z Worda, skany wymagają OCR |
| Słownik offline | 114 215 haseł, 125 720 wpisów i 1 437 842 powiązania form odmiany; znaczenia, przykłady i źródła |
| Pamięć | Notatki, historia rozmów, źródła, poprawki, cofanie zmian i eksport JSON |
| Matematyka | Obsługiwane działania, równania, pochodne, całki, macierze i wykresy przez narzędzia obliczeniowe |
| Logika formalna | Parser nawiasów i moduł operatorów T/F/U z krokami obliczenia |
| Sygnały | Serie liczbowe JSON, wykresy i uczona ocena wybranych trendów, anomalii i okresowości |
| Obsługa | Interfejs PL/EN, Enter wysyła, Shift+Enter dodaje wiersz, nowa rozmowa, pomoc i przykłady |

Rozpoznawanie swobodnych poleceń pozostaje ograniczone. Panel oraz integracje aplikacyjne zachowują dotychczasowe wdrożone wagi. Poniższa ocena dotyczy rozwijanego wspólnego modelu językowego.

## Aktualna ocena modelu językowego

Przyjęto zapis po kontroli wcześniejszych odpowiedzi. Jest używany jako punkt wyjścia dalszych testów; nie zastąpił modelu rozmowy w panelu.

| Sprawdzian | Wynik |
|---|---:|
| Wcześniejsze odpowiedzi o faktach i języku — chroniony zestaw powtórek | **48/48**, zachowane |
| Odczyt i weryfikacja podanej tablicy logiki trójstanowej | **47/69**, wcześniej 38/69 |
| Poprawne przypadki logiki z poprzedniego etapu | **46/46**, zachowane |
| Nowe opisy zmiany godziny: inne pary liczb i sformułowania, bez podpowiedzi | **3/16** |

W teście 69 przypadków poprawna tablica reguł trafia jako treść źródła do enkoderów, a odpowiedź generuje sieć. Wyniki nie są podmieniane odpowiedzią nauczyciela. To ocena czytania źródła, odrębna od formalnego modułu logiki w aplikacji.

Rozbicie wyniku według oczekiwanej wartości: **T {state_correct['T']}/{state_total['T']}**, **F {state_correct['F']}/{state_total['F']}**, **U {state_correct['U']}/{state_total['U']}**. Rozpoznawanie fałszu i nowych parafraz pozostaje głównym brakiem. Wynik 48/48 mierzy zachowanie znanego zestawu, a 3/16 pokazuje ograniczone przenoszenie umiejętności na nowe opisy.

Najnowsza wspólna pętla internetowa została zatrzymana po regresji; jej wagi odrzucono. Bieżące korekty odbywają się na kontrolowanych przykładach. Zwykła rozmowa nie uruchamia treningu wag.

[Zakres oceny i decyzja o wagach]({BASE}docs/OCENA_TSI_2026-10-23.md). [Przebieg prac i wcześniejsze wyniki]({BASE}HISTORIA_TSI.md).

## Model i rozmiar

Rozwijany wariant zawiera **dwa enkodery z H512 i macierzami językowymi oraz własny dekoder transformera z uwagą krzyżową**. Wspólny zapis obejmuje enkodery i dekoder. Dekoder ma 4 warstwy, 4 głowy uwagi, szerokość 256 i kontekst 384 tokenów łącznie z poleceniem i odpowiedzią.

Pomiar z **23 października 2026**; MB = 1 000 000 bajtów. Wiersze opisują różne zakresy i nie stanowią rozmiaru gotowej paczki portable.

| Zakres | Parametry lub rozmiar |
|---|---:|
| Dwa enkodery | **10 147 343 parametry** |
| Dekoder z uwagą krzyżową | **4 705 796 parametrów** |
| Wspólny model | **14 853 139 parametrów** |
| Same parametry modelu w FP32 | **{pl(size['parameter_MB'])} MB** |
| Zapis przyjętych wag razem ze stanem treningu | **{pl(size['checkpoint_MB'])} MB** |
| Lokalny katalog aplikacji z kodem, danymi, modułami i artefaktami; bez treningów, kopii, osobnego runtime i testów | **{pl(app['application_MB'])} MB** |

Osobne środowisko Pythona nie jest wliczone w pomiar katalogu aplikacji. Nowy model badany jest przechowywany osobno; nie włączono go do nowej paczki portable. [Dokładne zakresy pomiaru]({BASE}docs/POMIAR_TSI_2026-10-23.json).

## Jak korzystać z lokalnej instalacji

Uruchom **URUCHOM_TSI.bat**. Domyślny adres panelu to `127.0.0.1:8791`. **ZATRZYMAJ_TSI.bat** zatrzymuje aplikację. Repozytorium dokumentacyjne nie zawiera instalatora obecnych wag.

| Przykład polecenia | Zastosowanie |
|---|---|
| `Przeczytaj: Anna daje książkę Markowi.` | Dodanie źródła |
| `Komu Anna daje książkę?` | Pytanie do podanego materiału |
| `słownik: państwo` | Znaczenia ze słownika offline |
| `Wyznacz pochodną i całkę: x^2` | Narzędzia matematyczne |
| `logika: NOT (T AND U) OR F` | Formalne obliczenie z krokami |
| `zapamiętaj: termin = piątek` | Trwała notatka |

## Podgląd panelu

Zrzuty z 20 października przedstawiają panel aplikacji i przykładowe dane. Układ panelu jest niezależny od opisanej oceny nowych wag.

![Rozmowa i polecenia TSI](https://raw.githubusercontent.com/jbackk-lang/AI-SI-TSI/main/docs/tsi-panel-2026-10-20.png)

![Dokumenty i wklejanie treści](https://raw.githubusercontent.com/jbackk-lang/AI-SI-TSI/main/docs/tsi-documents-2026-10-20.png)

[Historia]({BASE}HISTORIA_TSI.md) · [Słownik: Kaikki/Wiktextract](https://kaikki.org/dictionary/rawdata.html) · [TSI-math-validator-5](https://github.com/jbackk-lang/TSI-math-validator-5)
'''

assessment = f'''# Ocena TSI — 23 października 2026

## Przyjęty zapis

Przyjęto punkt po **6 krokach zrównoważonego utrwalania czasu**, z enkoderami i dekoderem w jednym zapisie. Identyfikator SHA-256: `{registry['accepted']['sha256']}`.

- Chroniony zestaw faktów i języka: **48/48**.
- Odczyt tablicy reguł: **47/69**, przy zachowaniu **46/46** wcześniej poprawnych przypadków.
- Nowe opisy czasu bez podpowiedzi: **3/16**. Zmieniono pary godzin oraz sformułowanie opisu; zbiór jest odrębny od ćwiczeń.
- Podział logiki: T **{state_correct['T']}/{state_total['T']}**, F **{state_correct['F']}/{state_total['F']}**, U **{state_correct['U']}/{state_total['U']}**.

Wagi przyjęto do dalszych testów. Panel, MUZ i walidator zachowują poprzednie wdrożone modele. Swobodny odczyt nowych opisów i klasa F pozostają niewystarczające do wdrożenia nowego generatora rozmowy.

## Procedura

Generowano pełne odpowiedzi z zapisanych i ponownie wczytanych wag. Kontrola wymaga zakończenia odpowiedzi i poprawnej treści; nie wystarcza znalezienie właściwej liczby w błędnym zdaniu. Dla czasu oddzielono godzinę poprzednią od aktualnej. W sprawdzianie logiki poprawna wartość reguły jest podawana jako tekst źródła tylko enkoderom; dekoder sam wybiera tokeny odpowiedzi.

Zamrożone reguły i macierze kontrolowano przed i po aktualizacjach. Przypadki kontrolne to powtarzane przykłady, a nie nowy test ogólnej sprawności. Test czasu obejmuje nowe pary i nowe brzmienie tekstu; ma 16 zadań i nie zawiera podpowiedzi.

## Dobór punktu

Punkt po 10 krokach zachował **48/48**, lecz utrzymał tylko **45/46** dotychczasowych poprawnych odpowiedzi logicznych. Został odrzucony. Punkt po 6 krokach zachował **48/48 i 46/46**, a pełny odczyt logiki dał **47/69**.

Przygotowany program godzin obejmował 40 przykładów: pięć par godzin, obie kolejności, pytania o obie role i wersje z podpowiedzią oraz bez niej. Każda godzina występuje w nim jako wynik cztery razy. Przyjęty wcześniejszy zapis pochodzi z 6. kroku; zobaczył pierwsze trzy pary tego programu. Dodatkowe powtórki trudnej pary 9/19 obejmowały oba kierunki z jednakową częstością.

## Wniosek

Uzyskano poprawę kontrolowanego odczytu źródła z **38/69 do 47/69**, przy zachowaniu zestawu **48/48**. Wynik **3/16** ogranicza zakres tego postępu: inne sformułowanie nadal może prowadzić do odpowiedzi na inny typ pytania. Następna praca powinna poszerzać odczyt ról i parafraz, a nie utrwalać jedną liczbę lub jeden szablon.
'''

history_section = f'''

## 23 października 2026 — wspólny dekoder, źródła i równowaga powtórek

Połączono dwa enkodery z natywnym dekoderem autoregresyjnym przez uwagę krzyżową. Łącznie model ma 14 853 139 parametrów. Kod i pełne wagi pozostają lokalnie. Zapis obejmuje obie części wejściowe i dekoder; nie użyto wag zewnętrznego modelu językowego.

Wykryto brak przekazywania jawnych ról S1/S2 w jednej ścieżce oraz interpretowanie małych odchyleń uczonych flag jako prawdy przez konwersję na bool. Poprawiono przekazywanie ról i odczyt flag z progiem. Nie uznano tych poprawek za automatyczne potwierdzenie poprawności całej rozmowy.

Przyjęty przed ostatnią korektą zapis zachowywał 48/48 odpowiedzi i uzyskiwał 38/69 przypadków odczytu reguł. Sieć miała tendencję do wybierania T lub U, a odczyt F pozostawał błędny. Próba śledzenia wykazała, że zmiana źródła zmienia reprezentacje enkoderów i wyjście uwagi; sygnał docierał, mimo błędnej decyzji dekodera.

W jednej późniejszej, odrzuconej serii popełniono błąd w celu uczenia: lista klas zawierała T/F/F/U, a indeks celu U wskazywał drugie F. Poprawiono ją do unikalnego T/F/U, dodano sprawdzenie identyfikatorów tokenów i kierunku gradientu. Wadliwych wag nie przyjęto. Sama poprawka etykiet nie usunęła pozostałych błędów czytania.

Trening wskazywania fragmentu z wynikiem reguły poprawił odczyt do 46/69 i zachował poprzednie 38 poprawnych przypadków, ale dał 47/48 na chronionych faktach. Pomyłka dotyczyła odwróconej zmiany godziny. Harmonogram powtórek faworyzował 19→9; poprawiono dobór, dodając oba kierunki i obie role czasu.

Zrównoważony program miał 40 przykładów, po 20 z podpowiedzią i bez niej, po 20 pytań o czas aktualny i poprzedni. Wyniki każdej godziny występowały jednakowo często w tym programie. Oddzielono 16 zadań z nowymi parami i inną parafrazą, bez podpowiedzi. Dodatkowe powtórki pary 9/19 były symetryczne.

Punkt po 10 krokach dał 48/48, ale stracił jeden z 46 poprawnych przypadków logiki — U IMPLIES T. Odrzucono go. Przyjęto punkt po 6 krokach: **48/48**, zachowane **46/46**, a pełna kontrola odczytu dała **47/69**. Na nowych opisach czasu uzyskano **3/16**. To przyjęty punkt do dalszych testów, nie podmiana panelu ani potwierdzenie swobodnego rozumienia języka.

Nowa wspólna pętla internetowa rzeczywiście pobrała artykuł „Rekurencja” z Wikipedii (rewizja 80072510), przeprowadziła trening i wykryła pogorszenie: zachowano 23/38 poprzednich przypadków logiki, bez opanowania nowej definicji (0/1). Wagi odrzucono, a pętlę zatrzymano. Materiał zachowano z adresem, rewizją i skrótem treści; nie wykonywano kodu pobranego ze strony.

Pomiar przyjętego modelu: **{pl(size['parameter_MB'])} MB** parametrów FP32 i **{pl(size['checkpoint_MB'])} MB** pełnego zapisu ze stanem treningu. Katalog aplikacji z kodem, danymi, modułami i artefaktami, z wyszczególnionymi wyłączeniami, zajmuje **{pl(app['application_MB'])} MB**. Nowy model jest przechowywany oddzielnie. Szczegółowy zakres jest w [pomiarze]({BASE}docs/POMIAR_TSI_2026-10-23.json).

Szczegóły obecnej oceny: [OCENA_TSI_2026-10-23.md]({BASE}docs/OCENA_TSI_2026-10-23.md). Poprzedni README przeniesiono do [archiwum]({BASE}docs/archiwum/README_przed_ocena_2026-10-23.md).
'''

history_path = PUB / 'HISTORIA_TSI.md'
history = history_path.read_text(encoding='utf-8-sig')
marker = '## 23 października 2026 — wspólny dekoder, źródła i równowaga powtórek'
if marker in history:
    raise RuntimeError('Assessment history already present; inspect before updating again')
measurement = {'model': size, 'application': app}
files = {
    'README.md': readme,
    'HISTORIA_TSI.md': history.rstrip() + history_section + '\n',
    'docs/OCENA_TSI_2026-10-23.md': assessment,
    'docs/POMIAR_TSI_2026-10-23.json': json.dumps(measurement, ensure_ascii=False, indent=2) + '\n',
}
for name, text in {**files, str(archive.relative_to(PUB)): archive.read_text(encoding='utf-8')}.items():
    if re.search(r'(?i)(?:[A-Z]:[\\/]Users[\\/]|file://|/Users/|/home/)', text):
        raise RuntimeError('Private path in publication: ' + name)
for name, text in files.items():
    target = PUB / name
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_text(text, encoding='utf-8')
(W / 'tsi-assessment-publication-files.json').write_text(json.dumps(list(files) + [str(archive.relative_to(PUB))], indent=2), encoding='utf-8')
(W / 'tsi-assessment-history-section.md').write_text(history_section, encoding='utf-8')
print(json.dumps({'documentation_files': list(files) + [str(archive.relative_to(PUB))],
                  'accepted_logic': logic_correct, 'time_transfer': transfer_correct,
                  'model_parameter_MB': size['parameter_MB'], 'application_MB': app['application_MB']}, ensure_ascii=False))
