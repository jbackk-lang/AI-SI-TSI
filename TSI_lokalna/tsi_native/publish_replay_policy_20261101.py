from pathlib import Path
import shutil
ROOT=Path(__file__).parent
PUB=ROOT.parent/'publish-ai-si-tsi-20261028'
LOCAL=Path('C:/Users/jback/Downloads/a/AI-SI-TSI')

def main():
    report='''# Nauka TSI: trzy powtórki na jeden nowy przykład

Od 1 listopada 2026 obowiązuje proporcja **3:1 w lekcjach językowych**. Każda czwórka to trzy wcześniej wprowadzone przykłady oraz jedna nowa para tekst–odpowiedź. Nowe pary nie są ponownie nazywane nowościami. Kolejka, liczniki, optymalizator i stan losowania są zapisywane razem z treningiem. Ochrona wcześniejszego czytnika i stałych reguł pozostaje osobnym składnikiem treningu i kontroli.

Pierwszy blok w tej proporcji zakończył się na zapisie **4827** wynikiem **5/8 małych kontroli podstaw**, wobec 4/8 na początku. Wróciło poprawne przedstawianie się, ale jedna wcześniej poprawna odpowiedź o Janie została utracona. Kontroler wykrył pogorszenie i zatrzymał blok. Czytnik: 47/48; transfer danych: 17/17; kopiowanie: 24/24; pola: 24/24; plany: 4/4; stałe reguły zweryfikowane.

Kolejna próba zachowuje 3:1 i kontynuuje ostatnie wagi. Każda trójka powtórek obejmuje pytanie o tekst, wierne kopiowanie oraz rozmowę. W powtórkach pytań o tekst częściej wybierane są dawne lekcje dotyczące utraconej odpowiedzi. Oryginalne pytanie kontrolne nie jest dopisywane jako polecenie ani zastępowane gotową odpowiedzią.

To nadal nauka podstaw. Swobodna rozmowa nie osiągnęła wymaganego poziomu. Nowych wag nie wdrożono w aplikacji. Podgląd lokalny pokazuje rzeczywiste liczniki powtórek i nowości oraz pełne wypowiedzi.
'''
    relative='docs/POWTORKI_3_DO_1_20261101.md'
    (PUB/relative).write_text(report,encoding='utf-8')
    readme=PUB/'README.md';body=readme.read_text(encoding='utf-8')
    body=body.replace('Obecny etap: diagnoza przepływu i kontroli odpowiedzi po zakończonym bloku treningu.',
                      'Obecny etap: nauka w proporcji trzech powtórek na jeden nowy przykład, z kontrolą utraty wcześniejszych odpowiedzi.')
    body=body.replace('Ostatni blok zakończył się na zapisie **4677**.','Wcześniejszy blok diagnostyczny zakończył się na zapisie **4677**.')
    marker='Obowiązuje proporcja **3 powtórki : 1 nowy przykład**'
    if marker not in body:
        body=body.replace('## Aktualny stan uczenia i kontroli\n',
            '## Aktualny stan uczenia i kontroli\n\nObowiązuje proporcja **3 powtórki : 1 nowy przykład** w lekcjach językowych. Pierwszy blok dał **5/8** kontroli podstaw; utrata jednej wcześniejszej odpowiedzi uruchomiła zatrzymanie i korektę powtórek. Kontynuowana jest ta sama linia wag. [Zasady i wynik](docs/POWTORKI_3_DO_1_20261101.md).\n')
    readme.write_text(body,encoding='utf-8')
    history=PUB/'HISTORIA_TSI.md';body=history.read_text(encoding='utf-8')
    marker='### Proporcja powtórek 3:1 — zapis 4827'
    if marker not in body:history.write_text(body+'\n\n'+marker+'\n\nUstawiono trzy powtórki na jeden nowy przykład. Blok: 5/8 kontroli podstaw, jedna utracona odpowiedź wykryta przez kontrolę dialogu. Kolejna próba dobiera powtórki według rodzajów zadań i utraconej odpowiedzi. [Zasady i wyniki](docs/POWTORKI_3_DO_1_20261101.md).\n',encoding='utf-8')
    for name in ('README.md','HISTORIA_TSI.md',relative):shutil.copy2(PUB/name,LOCAL/name)
    print('Replay policy and actual previous result documented, without code or weights.')

if __name__=='__main__':main()
