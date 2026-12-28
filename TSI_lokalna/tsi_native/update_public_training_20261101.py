import re,shutil
from pathlib import Path
ROOT=Path(__file__).parent
PUB=ROOT.parent/'publish-ai-si-tsi-20261028'
LOCAL=Path('C:/Users/jback/Downloads/a/AI-SI-TSI')

def main():
    detail=PUB/'docs/TRENING_TSI_20261101.md'
    text='''# Trening swobodnych odpowiedzi — 1 listopada 2026

**Swobodna rozmowa nie osiągnęła wymaganego poziomu. Trening trwa.** Działająca aplikacja zachowuje sprawdzony moduł odpowiedzi na nazwane dane. Poniższe próby dotyczą osobnej, kontynuowanej linii treningowej.

Po wykryciu słabego wykorzystania źródła dodano treningowe wskazywanie powiązań między tekstem wejściowym a odpowiedzią oraz uczony kanał kopiowania znaków ze źródła. Podczas swobodnego generowania sieć sama wybiera znaki i kanał wyjścia. Nie otrzymuje oczekiwanej odpowiedzi ani planu emisji.

Ostatni zakończony blok, zapis **4220**, dał **5/8 wiernych odpowiedzi w małej kontroli podstaw**. Próby obejmują powtarzanie, pytania o treść i krótką rozmowę. Są wielokrotnie używanymi kontrolami walidacyjnymi; nie stanowią niezależnego sprawdzianu ogólnej rozmowy.

| Wejście | Surowa odpowiedź sieci | Ocena |
|---|---|---|
| Ola czyta list. Co robi Ola? | Ola czyta list. | poprawna |
| Adam otwiera okno. Co robi Adam? | Adam otwiera okno. | poprawna |
| Jan niesie plecak. Jaką czynność wykonuje Jan? | Jan niesie plecak. | poprawna, inne sformułowanie pytania |
| Cześć, jak się nazywasz? | Cześć! Nazywam się TSI. | poprawna, pytanie obecne w nauce |
| Jak się nazywasz? | Jan niesie plecak. | błędna |
| Powtórz: Iga ogląda mapę. | Ina I. | błędna |
| Iga ogląda mapę. Co robi Iga? | Ina Isie plecak. | błędna |

Piątym poprawnym wynikiem było powtórzenie zdania „Ola czyta list.”. Odpowiedzi w tabeli są wynikiem surowej generacji, nie aplikacyjnych reguł grzecznościowych. W tym bloku zachowano odczyt **48/48**, transfer krótkich danych **17/17** oraz niezmienione stałe reguły logiczne. Kontrola reguł nie oznacza formalnego potwierdzenia każdej wypowiedzi sieci.

Dalszy trening uczy wyboru między kopiowaniem potwierdzonego tekstu a samodzielnym generowaniem. Enkoder i dekoder są uczone wspólnie; zachowywane są wagi, optymalizator, losowanie i pozycja w kolejce lekcji. Spadek straty nie wystarcza do uznania rozmowy za gotową.

Lokalna linia treningowa z uczonym kanałem źródłowym ma **9 040 880 parametrów**. Sprawdzony moduł aplikacyjny na zapisie 3944 ma **9 040 623 parametry**. Są wykazywane oddzielnie. Kod, bieżące wagi i pamięć pozostają lokalnie.
'''
    assert not re.search(r'(?i)(?:[A-Z]:[\\/]Users[\\/]|file://)',text)
    detail.write_text(text,encoding='utf-8')
    readme=PUB/'README.md';body=readme.read_text(encoding='utf-8')
    body=body.replace('| Nowa sieć współdzielonego odczytu i generowania |','| Sieć modułu źródłowego, zapis 3944 |')
    marker='[Przebieg treningu i surowe odpowiedzi]'
    if marker not in body:
        needle='## Wielkość'
        body=body.replace(needle,'Ostatni zakończony blok (zapis **4220**) poprawnie wykonał **5/8 małych kontroli podstaw**, w tym pytanie o czynność i poznane pytanie o nazwę TSI. Nowe sformułowanie pytania o nazwę i nowe imię nadal sprawiają trudność. **To etap nauki podstaw, nie zaliczona swobodna rozmowa.** [Przebieg treningu i surowe odpowiedzi](docs/TRENING_TSI_20261101.md).\n\n'+needle,1)
    readme.write_text(body,encoding='utf-8')
    history=PUB/'HISTORIA_TSI.md';body=history.read_text(encoding='utf-8')
    marker='### Kontynuacja treningu — zapis 4220'
    if marker not in body:
        history.write_text(body+'\n\n'+marker+'\n\nDodano treningowe powiązanie odpowiedzi ze źródłem i uczony kanał kopiowania. Kontrole podstaw: 0/8 → 1/8 → 5/8; odczyt zachowany 48/48 i 17/17. Nowe imię i krótsze pytanie nadal błędne. Trening trwa. [Surowe odpowiedzi i zakres](docs/TRENING_TSI_20261101.md).\n',encoding='utf-8')
    for relative in ('README.md','HISTORIA_TSI.md','docs/TRENING_TSI_20261101.md'):
        shutil.copy2(PUB/relative,LOCAL/relative)
    print('Training evidence prepared; documentation only.')

if __name__=='__main__':main()
