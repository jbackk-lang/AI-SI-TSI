"""Enable only the acceptance-tested bounded source route, with audit hashes."""
import hashlib,json
from pathlib import Path
ROOT=Path(__file__).parent
APP=Path((str(__import__('pathlib').Path(__file__).resolve().parents[1] / 'tsi_general')))

def main():
    checks={}
    for name in ('GROUNDED_APPLICATION_CHECK_20261101.json','GROUNDED_SENTENCE_CHECK_20261101.json'):
        path=ROOT/name;data=json.loads(path.read_text(encoding='utf-8'))
        assert data['passed']==data['total']
        checks[name]=dict(passed=data['passed'],total=data['total'],sha256=hashlib.sha256(path.read_bytes()).hexdigest())
    config_path=APP/'config.json'
    config=json.loads(config_path.read_text(encoding='utf-8'))
    config['grounded_sentence']['enabled']=True
    config_path.write_text(json.dumps(config,ensure_ascii=False,indent=2)+'\n',encoding='utf-8')
    record=dict(state='enabled',scope='labeled source data -> native planned sentence',
                checks=checks,weights_changed=False,raw_dialogue_generator_deployed=False,
                rollback='restore config.json, document_material.py, assistant.py and knowledge_service.py from backups/before-grounded-sentence-20261101; remove grounded_sentence_service.py')
    (ROOT/'GROUNDED_DEPLOYMENT_20261101.json').write_text(json.dumps(record,ensure_ascii=False,indent=2)+'\n',encoding='utf-8')
    docs=APP.parent/'docs';docs.mkdir(exist_ok=True)
    text='''# Odczyt danych i pełne odpowiedzi — 1 listopada 2026

W lokalnej aplikacji włączono ścieżkę: pytanie → odczyt nazwanych pól → kontrola źródła i roli → plan zdania → wykonanie planu przez dekoder TSI → kontrola końcowego tekstu.

Przykład: dodaj w „Dokumenty i tekst źródłowy” tekst `Objętość: 3 l. Gotowanie: 75 min.`, zaznacz pracę z materiałem i zapytaj „Jaka jest objętość?”. Odpowiedź: **Wartość pola „Objętość” wynosi 3 l.** Pytanie „Podaj obie wartości” daje dwa pełne zdania. Zmiana materiału z 3 l na 8 l zmienia odpowiedź na 8 l.

Sprzeczne wartości tego samego pola wymagają uzgodnienia. Niepotwierdzony odczyt nie otrzymuje zmyślonej liczby. Pytanie o zaznaczony materiał nie jest już przejmowane przez domyślne wyszukiwanie w Wikipedii; jawne polecenie wyszukiwania pozostaje osobną operacją.

Zakres: krótkie dane zapisane jako `Nazwa: wartość`. Materiał i pytanie muszą mieścić się w oknie 512 tokenów bajtowych. Dłuższy materiał przechodzi do dotychczasowego czytnika, bez cichego obcinania. Sprawdzono pytania po polsku i polskie lub angielskie brzmienie odpowiedzi. Nazwy pól źródłowych są zachowane.

To generowanie według jawnego planu gramatycznego. Dekoder emituje tekst; błędny tekst jest odrzucany, a nie podmieniany na wzorzec. Surowy generator swobodnej rozmowy nie osiągnął wymaganego poziomu i nie został włączony w tej ścieżce.

Kontrole: 23/23 prób pełnych zdań (w tym nowe etykiety, jednostki i godziny), 10/10 prób całej aplikacji (w tym zmiana danych w tej samej rozmowie), odrzucenie celowo uszkodzonego wyjścia. Wagi nie były zmieniane. Czas po rozgrzaniu w podstawowej próbie aplikacji: około 2–3 s; start procesu jest dłuższy. Te wyniki dotyczą opisanych prób i zakresu.

Dotychczasowe narzędzia matematyczne, powitania i główny rdzeń aplikacji pozostają aktywne. Nowy moduł jest lokalnym dodatkiem o identyfikatorze `TSI-grounded-step-3944`; stan aplikacji pokazuje go oddzielnie od głównego rdzenia. To nie jest pełna wymiana modelu we wszystkich zastosowaniach.
'''
    (docs/'ODCZYT_ODPOWIEDZI_20261101.md').write_text(text,encoding='utf-8')
    readme=APP.parent/'README.md';body=readme.read_text(encoding='utf-8')
    marker='<!-- grounded-sentence-20261101 -->'
    if marker not in body:
        first,rest=body.split('\n',1)
        block='\n'+marker+'\n**Aktualizacja lokalna: 1 listopada 2026.** Włączono nowy odczyt nazwanych danych i budowanie pełnych, sprawdzanych zdań. Testy: **23/23** prób zdań, **10/10** prób całej aplikacji. Poprawiono pierwszeństwo zaznaczonego materiału przed automatycznym wyszukiwaniem. [Zakres, przykłady i wyniki](docs/ODCZYT_ODPOWIEDZI_20261101.md). Swobodna rozmowa nie osiągnęła wymaganego poziomu.\n\nPoniższy opis bazowy dotyczy wcześniejszego modelu i zachowanych narzędzi.\n'
        readme.write_text(first+'\n'+block+rest,encoding='utf-8')
    print(json.dumps(dict(enabled=True,checks=checks),ensure_ascii=False))

if __name__=='__main__':main()
