from pathlib import Path
import shutil
ROOT=Path(__file__).parent
PUB=ROOT.parent/'publish-ai-si-tsi-20261028'
LOCAL=Path('C:/Users/jback/Downloads/a/AI-SI-TSI')

def main():
    readme=PUB/'README.md';body=readme.read_text(encoding='utf-8')
    body=body.replace('Ostatni zakończony blok (zapis **4220**)','Najlepszy dotąd blok (zapis **4220**)')
    marker='Bieżąca nauka obejmuje szerszy materiał'
    if marker not in body:
        body=body.replace('[Przebieg treningu i surowe odpowiedzi](docs/TRENING_TSI_20261101.md).',
            'Bieżąca nauka obejmuje szerszy materiał i powtórki po pogorszeniu kolejnej próby. [Przebieg treningu i surowe odpowiedzi](docs/TRENING_TSI_20261101.md).')
    readme.write_text(body,encoding='utf-8')
    detail=PUB/'docs/TRENING_TSI_20261101.md';body=detail.read_text(encoding='utf-8')
    body=body.replace('Ostatni zakończony blok, zapis **4220**','Najlepszy dotąd zakończony blok, zapis **4220**')
    marker='## Kolejna próba i powtórki'
    if marker not in body:
        body+='''

## Kolejna próba i powtórki

Dodatkowy nadzór wyboru kopiowania w kolejnym bloku pogorszył wynik do **3/8** (zapis **4317**). Nie wdrożono go w aplikacji. Lepszy zapis 4220 zachowano; dalsza nauka kontynuuje najnowszą linię wag, bez automatycznego cofania.

Wyłączono dodatkowe wymuszanie wyboru kanału. Nowy blok ma bardziej zróżnicowane przykłady kopiowania poprawnych zdań, 12 imion, 8 czynności i warianty pytań dialogowych. Kategorie są równoważone; każdy krok zawiera też powtórkę dawnej lekcji. Publiczne teksty służą tu do ćwiczenia wiernego powtarzania, a nie automatycznego zatwierdzania zawartych w nich faktów. Nie ma jeszcze wyniku potwierdzającego ukończenie tego etapu.
'''
    detail.write_text(body,encoding='utf-8')
    for relative in ('README.md','docs/TRENING_TSI_20261101.md'):
        shutil.copy2(PUB/relative,LOCAL/relative)
    print('Current regression and ongoing correction documented.')

if __name__=='__main__':main()
