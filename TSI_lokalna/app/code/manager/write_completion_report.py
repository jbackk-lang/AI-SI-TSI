from pathlib import Path
import json
HERE=Path(__file__).resolve().parent;OUT=HERE.parents[1]/'outputs/tsi_manager_2026-10-15';DEST=OUT/'composite_selection_verified'

def main():
 v=json.loads((DEST/'verification.json').read_text(encoding='utf-8'));audit=json.loads((DEST/'COMPLETION_AUDIT.json').read_text(encoding='utf-8'))
 assert v['activated'] and v['bounded_threshold_met'] and audit['status']=='complete_bounded_goal_verified'
 names={'solve':'Rozwiązanie równania','solve_plot':'Rozwiązanie i wykres','plot':'Sam wykres','clarify':'Dopytanie o cel','unsupported':'Cel poza możliwościami'}
 table='\n'.join(f"| {names[label]} | {r['correct']}/{r['n']} |" for label,r in v['per_class'].items())
 text=f'''# Potwierdzona poprawa lokalnego menedżera TSI

**Zastosowano wynik72/80 (90%) w stałym teście pięciu celów.** Początkowy wariant miał68/80, poprzednia zastosowana poprawa71/80. Zachowano wszystkie wcześniej poprawne odpowiedzi. W zestawie wcześniejszych zadań pozostało240/240. Stała próbka pełnego wykonania przeszła10/10 prób, dodatkowe właśnie poprawione polecenie1/1, podstawowe sprawdzenia integracji4/4.

| Rodzaj polecenia | Poprawne |
|---|---:|
{table}

Naprawione polecenie „obok obrazu funkcji przygotuj obliczenie jej pierwiastków” uruchamia teraz zarówno rozwiązanie równania, jak i wykres. W próbie wykonania sprawdzono pierwiastki±8 dla x²−64 oraz wartości wykresu. Zachowano wcześniejszą naprawę polecenia o wyznaczeniu pierwiastków z pominięciem grafiki.

Nowa wyuczona poprawka wykorzystuje dwie dostrojone górne warstwy wcześniej uczonego polskiego HerBERT-a. Dolne10 warstw i embeddingi pozostają zamrożone. Jej udział wybrano na wcześniej ujawnionym zestawie roboczym. Oryginalne11 chronionych plików rdzenia i narzędzi TSI ma niezmienione sumy kontrolne. Poprzedni manifest i pliki modelu zachowano do cofnięcia aktualizacji. Zastosowanie dotyczy lokalnego menedżera poleceń, nie zmiany oryginalnego rdzenia ani uruchomienia usługi sieciowej.

## Granice wyniku

Pozostało8 błędów, wymienionych w [osobnym pliku](POZOSTALE_BLEDY.md).90% dotyczy całego zestawu; nie każda klasa osiąga90%. Wszystkie przykłady są syntetyczne. Wyrażenie matematyczne i przedział wykresu podaje się osobno. To nie jest dowód uniwersalnego rozumienia języka ani skuteczności w populacji rzeczywistych użytkowników.

Ten sam finał80 oceniano wcześniej dla innych wariantów. Nie zmieniono jego zdań, etykiet ani liczebności. Audyt nie znalazł jego dosłownych zdań w sprawdzonych lokalnych zbiorach treningowych; nie daje to dostępu do danych wcześniejszego publicznego pretrainingu. Dane robocze służyły do doboru poprawki, a wynik ponowionego benchmarku nie jest nowym, jednorazowym niezależnym potwierdzeniem.

HerBERT: Mroczkowski, Rybak, Wróblewska, Gawlik (Allegro / IPI PAN), CC BY4.0. Wiedza językowa pochodzi z zewnętrznego wcześniejszego uczenia, a nie z TSI uczonej od zera. [Model źródłowy](https://huggingface.co/allegro/herbert-base-cased), [pochodzenie i modyfikacje](POCHODZENIE.md).

[Weryfikacja wykonania](POTWIERDZENIE.md) · [Audyt zakończenia](COMPLETION_AUDIT.json) · [Manifest do cofnięcia](rollback_manifest.json).
'''
 (DEST/'WYNIKI.md').write_text(text,encoding='utf-8')
 errors=[r for r in v['final']['rows'] if not r['correct']]
 assert len(errors)==8
 body='# Pozostałe błędy stałego testu80\n\nNie użyto ich do ręcznego nadpisywania odpowiedzi modelu. Zestaw pozostaje niezmieniony.\n\n| Polecenie | Oczekiwany cel | Rozpoznany cel |\n|---|---|---|\n'
 body+='\n'.join(f"| {r['text']} | {names[r['expected']]} | {names[r['predicted']]} |" for r in errors)+'\n'
 (DEST/'POZOSTALE_BLEDY.md').write_text(body,encoding='utf-8')
 path=DEST/'POTWIERDZENIE.md';proof=path.read_text(encoding='utf-8').replace('# Potwierdzenie bezpośredniego uczenia','# Potwierdzenie wyuczonej poprawki').replace('Nowe polecenia:','Stały test80 poleceń:').replace('Ewentualna aktywacja dotyczy','Zastosowana aktualizacja dotyczy')
 proof+='\nTen sam benchmark80 był wcześniej oceniany dla innych wariantów. Nie jest to nowy niezależny test jednorazowy. Szczegóły i pozostałe błędy: [wyniki](WYNIKI.md).\n';path.write_text(proof,encoding='utf-8')
 print(str(DEST/'WYNIKI.md'))

if __name__=='__main__':main()
