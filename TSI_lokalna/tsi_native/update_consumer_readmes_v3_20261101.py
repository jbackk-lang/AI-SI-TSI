"""Documentation only; no model, code or private data is copied to publication."""
from pathlib import Path
ROOT=Path(__file__).parent
entries=[
 (ROOT.parent/'tsi_muz_github_docs',Path('C:/Users/jback/Downloads/a/TSI-MUZ'),'''## Podłączone TSI — 1 listopada 2026

MUZ korzysta ze wspólnej lokalnej instalacji **TSI z generatorem odpowiedzi 3**. Odczyt ról, układanie wypowiedzi, zaprzeczenia, przyczyny, skutki i odwołania w rozmowie są dostępne przez pomocnika. Dane budżetu nadal obsługują narzędzia MUZ; obliczenia kwot pozostają dokładne do grosza.

Pomocnik rozdziela **rozmowę o podanej treści** od **kontekstu panelu i wiersza**. „Dlaczego?” po odczytanym tekście odnosi się do tego tekstu. Wskazanie kosztu lub powrót do pytania o panel przełącza zakres na dane MUZ. Wybrany wiersz, termin i niezapisany formularz zachowują swój dotychczasowy odczyt.

Nowa wersja jest wykrywana przez kontrolę plików wspólnego modułu i manifestu modelu. Proces rozmowy przeładowuje się przy kolejnym żądaniu, zachowując lokalny kontekst i pamięć. Dane i rozmowy MUZ pozostają w jego własnym katalogu roboczym.

**Próba podłączenia: 10/10.** Obejmuje wieloturową rozmowę z generatorem 3, identyfikację wersji, zachowanie kontekstu po przeładowaniu, kwotę **1234,56 zł** i termin **15.11.2026** na sztucznym wierszu oraz reset rozmowy. Dane testowe nie pochodziły z rachunków użytkownika.

Przykład: `Iga czyta list, bo Leon otwiera okno. Co robi Iga?` → **Iga czyta list.** Kolejne `Dlaczego?` → **Iga czyta list, ponieważ Leon otwiera okno.** Zmiana panelu lub wybranego wiersza zmienia zakres pomocy.

Gotowa wypowiedź jest sprawdzana względem źródła. Wraca także do obserwacji gałęzi K, która jest kierunkowskazem obok kontroli ról, negacji i relacji. Podłączenie nie oznacza nowego treningu modelu ani aktualizacji wydanych paczek portable.

[Zakres wspólnego TSI](https://github.com/jbackk-lang/AI-SI-TSI) · [Historia poprzedniego README](docs/archiwum/README_przed_TSI3_20261101.md).

'''),
 (ROOT.parent/'publish-math-20261029',Path((str(__import__('pathlib').Path(__file__).resolve().parents[1] / 'app'))),'''## Podłączone TSI — 1 listopada 2026

Walidator korzysta ze wspólnej lokalnej instalacji **TSI z generatorem odpowiedzi 3**. Pomocnik układa wypowiedzi z odczytanych ról, zachowuje zaprzeczenia i zależności oraz obsługuje kolejne pytania o podany materiał. Rozpoznane dane i wzory nadal trafiają do narzędzi matematycznych walidatora.

Rozmowa i aktywne zadanie mają jawne pierwszeństwo. Nowy tekst użytkownika i pytania o niego trafiają do rozmowy TSI. **Wskazówka, wybrany wymiar i polecenie nauczyciela** odnoszą się do bieżącego zadania. Zmiana zadania lub wskazanego pola zmienia zakres, żeby poprzednia rozmowa nie przejęła pytania o nowy wzór.

**Próba podłączenia: 11/11.** Obejmuje wieloturową rozmowę, sprawdzenie wersji, przeładowanie z zachowaniem kontekstu, wybraną wysokość **7,25 cm**, logikę Kleene’a (**F ∧ U = F**, **T ∧ U = U**) i nową rozmowę. Kontrola obejmuje odrębnie transport TSI, dane zadania i wyniki narzędzi.

Przykład rozmowy: `Iga czyta list, bo Leon otwiera okno. Co robi Iga?` → **Iga czyta list.** Po `Dlaczego?` pomocnik układa zdanie z przyczyną. Po wybraniu pola wysokości wyjaśnia wskazaną wysokość i jej jednostkę.

Gotowa wypowiedź jest sprawdzana pod względem ról, obiektów, negacji i relacji względem materiału. Gałąź K otrzymuje także propozycję odpowiedzi; jej stan jest osobną obserwacją, nie jedynym kryterium poprawności. Obliczenia, geometria, jednostki i tablice logiki zachowują swoje narzędzia.

**Ta aktualizacja dotyczy pełnej lokalnej aplikacji.** Publiczne demo i wcześniej wydane ZIP-y pozostają osobnymi wydaniami. Nowy kod, wagi i pamięć TSI nie są publikowane.

[Zakres wspólnego TSI](https://github.com/jbackk-lang/AI-SI-TSI) · [Historia poprzedniego README](docs/archiwum/README_przed_TSI3_20261101.md).

''')]

def main():
    for publication,local,section in entries:
        path=publication/'README.md';text=path.read_text(encoding='utf-8')
        archive=publication/'docs/archiwum/README_przed_TSI3_20261101.md';archive.parent.mkdir(parents=True,exist_ok=True)
        if not archive.exists():archive.write_text(text,encoding='utf-8')
        # The old dated introduction is preserved in the archive. Existing user
        # instructions, release links and screenshots remain in the README.
        text=text.replace('**Stan wersji lokalnej: 29 października 2026.**','**Stan wersji lokalnej: 1 listopada 2026.**',1)
        marker='## TSI dopasowane do panelu' if local.name=='TSI-MUZ' else '## Poziomy geometrii i zadania nauczyciela'
        first=text.index('## Potwierdzony')
        end=text.index(marker)
        text=text[:first]+section+text[end:]
        path.write_text(text,encoding='utf-8')
        # The local README is copied by the shell with the required write access.
        print(str(path))

if __name__=='__main__':main()
