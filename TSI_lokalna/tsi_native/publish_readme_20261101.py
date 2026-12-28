"""Prepare explicit documentation only; Git commit/push is performed separately."""
import json,re,shutil
from pathlib import Path
ROOT=Path(__file__).parent
PUB=ROOT.parent/'publish-ai-si-tsi-20261028'
LOCAL=Path('C:/Users/jback/Downloads/a/AI-SI-TSI')

def main():
    size=json.loads((ROOT/'MODEL_SIZE_20261101.json').read_text(encoding='utf-8'))
    previous=(PUB/'README.md').read_text(encoding='utf-8')
    archive=PUB/'docs/archiwum/README_przed_2026-11-01.md'
    if not archive.exists():
        old=re.sub(r'\]\(docs/','](../',previous)
        for name in ('HISTORIA_TSI.md','CONTRIBUTORS.md'):
            old=old.replace(']('+name+')','](../../'+name+')')
        archive.write_text(old,encoding='utf-8')
    detail='docs/ODCZYT_ODPOWIEDZI_20261101.md'
    shutil.copy2(LOCAL/detail,PUB/detail)
    content=f'''# AI-SI-TSI — lokalny system TSI

**Stan: 1 listopada 2026.** TSI łączy własną sieć enkoder–dekoder, słowniki, pamięć, jawne reguły oraz narzędzia obliczeniowe. Działa lokalnie; konsultacje AI i źródła internetowe są opcjonalne. **Swobodna rozmowa nie osiągnęła wymaganego poziomu — trwa jej trening.**

Repozytorium publikuje dokumentację. Aktualny kod TSI, wagi i prywatna pamięć pozostają lokalne.

## Co działa

- **Pytania o krótkie nazwane dane**: sieć wybiera wartość, kontrola sprawdza źródło i rolę, następnie dekoder wykonuje plan pełnego zdania. Obsługiwane są dwa fakty, zmiana materiału i sygnalizowanie sprzecznych wartości.
- **Praca z tekstem i dokumentami**: wklejanie materiału, obsługa TXT, MD, CSV, DOCX i PDF; DOC wymaga Microsoft Worda. Odczyt wzorów wymaga kontroli z oryginałem.
- **Narzędzia matematyczne**: obliczenia, równania, całki, pochodne i macierze przez lokalny solver. Dekoder składa odpowiedź według planu zadania.
- **Słowniki, odmiana i proste relacje zdań**: części mowy, przypadki, role i wybrane zaprzeczenia; trwałe notatki i kontekst rozmowy.
- **Jawne reguły logiki dwu- i trójstanowej**, niezależne od swobodnego generowania tekstu.
- **Panel PL/EN**: rozmowa, lokalne podpowiedzi, reguły grzecznościowe, daty i święta, pasek aktywności, ustawienia źródeł i konsultanta AI.

W pytaniach z zaznaczoną pracą na materiale naprawiono pierwszeństwo dokumentu przed domyślnym wyszukiwaniem w Wikipedii. Jawne polecenie wyszukiwania pozostaje dostępne.

## Przykłady aktualnej ścieżki odpowiedzi

W „Dokumenty i tekst źródłowy” wklej `Objętość: 3 l. Gotowanie: 75 min.`, wybierz pracę z materiałem i zadaj pytanie.

| Pytanie lub zmiana | Rzeczywista odpowiedź |
|---|---|
| Jaka jest objętość? | **Wartość pola „Objętość” wynosi 3 l.** |
| Podaj obie wartości | **Wartość pola „Objętość” wynosi 3 l. Wartość pola „Gotowanie” wynosi 75 min.** |
| Zamień materiał: objętość 8 l | **Wartość pola „Objętość” wynosi 8 l.** |
| Podaj jednocześnie objętość 3 l i 6 l | **Podane wartości wymagają uzgodnienia: Objętość: 3 l / 6 l.** |
| Jaka jest temperatura? | **Odczyt nie potwierdził odpowiedzi na podstawie tych danych.** |

To generowanie według jawnego planu gramatycznego. Błędny tekst dekodera jest odrzucany. Powyższy zakres dotyczy danych `Nazwa: wartość`, a nie dowolnego dokumentu ani swobodnej rozmowy. Okno nowego odczytu: **512 tokenów bajtowych** łącznie z pytaniem. Dłuższy materiał obsługuje dotychczasowy czytnik, bez cichego obcinania. Sprawdzono pytania po polsku oraz polskie i angielskie brzmienie odpowiedzi.

## Potwierdzone wyniki

| Kontrola z 1 listopada | Wynik |
|---|---:|
| Pełne zdania: etykiety, jednostki, godziny i brakujące dane | **23/23** |
| Cała aplikacja: materiał, sprzeczność, zmiana wartości, język, przywitanie i dodawanie | **10/10** |
| Celowo uszkodzone wyjście dekodera | **odrzucone** |
| Wagi podczas powyższych prób | **niezmienione** |

Po rozgrzaniu podstawowe odpowiedzi na dane trwały około **2–3 s** na użytym komputerze; start procesu jest dłuższy. Wyniki dotyczą tych prób i opisanego zakresu. [Szczegóły wdrożenia](docs/ODCZYT_ODPOWIEDZI_20261101.md).

## Aktualny trening

Kontynuowana jest jedna linia wag, od zapisu **3944**, z momentami optymalizatora i stanem losowania. Wspólnie uczą się enkoder, warstwy TIMDR, połączenie słownikowe i dekoder. Obecny etap obejmuje proste pełne zdania, pytania o ich treść i krótkie odpowiedzi dialogowe. Powtarzanie tekstu jest mierzone oddzielnie od odpowiadania na pytania.

Podczas treningu zapisywane są surowe wypowiedzi oraz kontrole zachowania odczytu, planowania i reguł. Sam spadek straty nie oznacza zaliczenia rozmowy. Włączony moduł odpowiedzi na nazwane dane korzysta z przypiętego, sprawdzonego zapisu; kolejne zmiany treningowe nie zmieniają go automatycznie.

## Wielkość

| Składnik | Aktualny pomiar |
|---|---:|
| Nowa sieć współdzielonego odczytu i generowania | **{size['parameters']:,} parametrów** |
| Jej parametry FP32 | **{size['parameter_bytes']/1048576:.2f} MiB** |
| Zapis kroku 3944 z optymalizatorem i stanem treningu | **{size['checkpoint_bytes']/1048576:.2f} MiB** |

To rozmiar nowej sieci, nie kompletnej instalacji ani portable. Główna dotychczasowa aplikacja zachowuje swój rdzeń i narzędzia; nowy moduł `TSI-grounded-step-3944` jest wykazywany oddzielnie. Słowniki, PyTorch, Python, dokumenty i kopie zajmują dodatkowe miejsce. [Wcześniejsze pomiary i wyniki](docs/archiwum/README_przed_2026-11-01.md).

## Uruchomienie lokalne

Uruchom **URUCHOM_TSI.bat** w katalogu instalacji i otwórz `http://127.0.0.1:8791/`. Repozytorium dokumentacyjne nie zawiera obecnego kodu ani gotowej nowej instalacji. Portable nie przebudowano w tym etapie.

W **Ustawienia AI i źródeł** można wybrać Gemini, OpenAI, Claude lub **Bez AI**. Klucze zapisuje się wyłącznie lokalnie. Bez klucza aplikacja pomija konsultację. Wyłączenie internetu pozostawia narzędzia i źródła lokalne. [Opis ustawień i źródeł](docs/archiwum/README_przed_2026-11-01.md#nauczyciel-ai--konfiguracja).

## Panel

Zrzut z **29 października 2026**, zachowany jako podgląd układu; nie przedstawia nowego sprawdzianu z 1 listopada.

![Panel TSI — przykład całki](docs/tsi-chat-current.png)

## Historia i pozostałe zastosowania

[Historia prac](HISTORIA_TSI.md) · [Poprzedni README](docs/archiwum/README_przed_2026-11-01.md) · [Uczestnicy](CONTRIBUTORS.md)

[Sprawdzian sygnałów z 29 października](docs/RAPORT_SYGNALY_2026-10-29.md) — diagnostyka awarii nie osiągnęła wymaganego poziomu.

[Walidator matematyczny](https://github.com/jbackk-lang/TSI-math-validator-5) · [MUZ](https://github.com/jbackk-lang/TSI-MUZ)

[Historyczne paczki starego AI-SI](https://github.com/jbackk-lang/AI-SI-TSI/releases/tag/archive-ai-si-2026-10-18) · [Spis i odtworzenie](docs/PACZKI_STAREGO_AI_SI.md)
'''
    content=content.replace(f"{size['parameters']:,}",f"{size['parameters']:,}".replace(',',' '))
    if re.search(r'(?i)(?:[A-Z]:[\\/]Users[\\/]|file://)',content):raise ValueError('Private path in README')
    (PUB/'README.md').write_text(content,encoding='utf-8')
    # Only aggregate, non-private test evidence is public.
    public=dict(date='2026-11-01',model_id='TSI-grounded-step-3944',
        full_sentences=dict(passed=23,total=23),application=dict(passed=10,total=10),
        corrupted_output_rejected=True,free_conversation_qualified=False,model_size=size)
    (PUB/'docs/WYNIKI_TSI_20261101.json').write_text(json.dumps(public,ensure_ascii=False,indent=2)+'\n',encoding='utf-8')
    history=PUB/'HISTORIA_TSI.md';body=history.read_text(encoding='utf-8')
    marker='## 2026-11-01 — odczyt i pełne odpowiedzi'
    if marker not in body:history.write_text(body+'\n\n'+marker+'\n\nWłączono lokalny odczyt nazwanych danych z kontrolą ról, źródła i końcowego zdania. Próby: 23/23 zdań, 10/10 całej aplikacji. Naprawiono pierwszeństwo zaznaczonego materiału przed domyślnym wyszukiwaniem. Kontynuowany jest trening swobodnej rozmowy; nie osiągnął wymaganego poziomu. [Szczegóły](docs/ODCZYT_ODPOWIEDZI_20261101.md). Poprzedni README przeniesiono do archiwum. Kod i wagi pozostają lokalnie.\n',encoding='utf-8')
    for relative in ('README.md',detail,'docs/archiwum/README_przed_2026-11-01.md','HISTORIA_TSI.md'):
        dest=LOCAL/relative;dest.parent.mkdir(parents=True,exist_ok=True);shutil.copy2(PUB/relative,dest)
    print('Prepared documentation only; local README synchronized.')

if __name__=='__main__':main()
