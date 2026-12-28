"""Full local learning evidence, separated from deployed-reader results."""
import json
from pathlib import Path
ROOT=Path(__file__).parent
def main():
    source=json.loads((ROOT/'SOURCE_ROLES_HTTP_CHECK_20261102.json').read_text(encoding='utf-8'))
    base=ROOT/'tsi_rebuild_20261028/runs'
    run=base/'dialogue-reading-joint-20261102-3'
    final=run/'assessment.json'
    if final.exists():
        training=json.loads(final.read_text(encoding='utf-8'));response=training['after'];before=training['before']['exact'];state='zakończony'
    else:
        response=json.loads((run/'live-answers.json').read_text(encoding='utf-8'));before=json.loads((run/'baseline.json').read_text(encoding='utf-8'))['responses']['exact'];state='w toku'
    lines=['# TSI — odczyt i trening, 2 listopada 2026','',
        '## Wdrożony odczyt', '',
        'Próba rozmowy na podstawie podanego tekstu: 30/30. Nowe reguły odczytu: 18/18. Wcześniejsze reguły: 35/35. Rzeczywisty panel po wdrożeniu: 5/5. To wyniki ograniczonego odczytu źródła, a nie ocena swobodnej rozmowy.', '',
        'Poprawiono mianownik równy biernikowi w jednoargumentowych zdaniach pogodowych. Angielski czytnik prostych zdań korzysta z lokalnego WordNetu; rozpoznaje podmiot, czasownik i zaprzeczenie. Nie zamienia możliwości ani przyszłości w stwierdzony fakt. Odpowiedź jest emitowana przez dotychczasowe wagi generatora z planu źródłowego.', '',
        '## Wspólny trening swobodniejszego generatora', '',
        'Pierwszy blok: 7/22 → 6/22, zatrzymany po 20 aktualizacjach z powodu pogorszenia. Drugi blok: 6/22 → 5/22, zakończony po 52 aktualizacjach. Odzyskano kopiowanie 24/24, utrzymano pola 24/24 i plany 4/4, ale wypowiedzi nie poprawiły się. Uczone są wspólnie enkoder, dekoder, TIMDR, wejście słownikowe i wyjście dialogowe.', '',
        'Następnie wykryto i naprawiono sprzeczne etykiety kopiowania: zmiana przecinka na kropkę wyłączała kopiowanie całej pierwszej części zdania. Dla „Ola czyta list.” stary nauczyciel oznaczał 0 bajtów do skopiowania, nowy 14 z 15. Pomiar gradientu bramki potwierdził zmianę kierunku z +0,425121 do −0,012379. Nie wykonywano przy tym aktualizacji wag. Poprawka dotyczy 31 ze 128 przykładów obecnego materiału.', '',
        f"Trzeci blok po naprawie nauczyciela: **{state}**, wynik {before}/22 → **{response['exact']}/{response['total']}**.", '',
        'Wagi treningowe pozostają w jednej linii z momentami optymalizatora i stanem losowania. Panel nie otrzymał pogorszonych wag. Swobodny generator nie osiągnął wymaganego poziomu.', '',
        'Generator z pamięcią podręczną i pełnym prefiksem daje zgodne wybory tokenów; największa zmierzona różnica logarytmów prawdopodobieństw wyniosła 0,00000763. Sam spadek straty nie jest liczony jako poprawa odpowiedzi.', '',
        '## Pełne odpowiedzi działającego panelu','']
    for i,row in enumerate(source['rows'],1):
        lines += [f"### {i}. Użytkownik",'',row['question'],'','**TSI:** '+str(row.get('answer','')),'']
    lines += ['## Pełne surowe odpowiedzi modelu treningowego','',
        'Poniżej są rzeczywiste wypowiedzi bez planu odpowiedzi i bez zastępowania ich rozwiązaniem nauczyciela. Błędne teksty celowo pozostają widoczne.','']
    for i,row in enumerate(response['outputs'],1):
        lines += [f'### {i}. Wejście','',row['source'],'','**Odpowiedź TSI:**','',row['text'],'',
                  '**Cel kontrolny:** '+row['answer'],'',f"Ocena: {'poprawna' if row['exact'] else 'wymaga poprawy'}.",'']
    path=ROOT/'PODGLAD_NAUKI_TSI_20261102.md';path.write_text('\n'.join(lines),encoding='utf-8')
    print(path)
if __name__=='__main__':main()
