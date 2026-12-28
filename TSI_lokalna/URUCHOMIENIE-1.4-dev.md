# TSI 1.4-dev — Chronoproces, Walidator i MUZ

Rozpakowane wydanie Windows x64. Uruchamiaj aplikacje z ich własnych plików:
- TSI: `START.bat`.
- Walidator: `Walidator\START.bat`.
- MUZ: `MUZ\START.bat`.

Zachowaj wspólny katalog. Oba moduły korzystają z usługi `tsi_general/integrated_math` i asystenta z tego wydania. Każdy moduł prowadzi osobny stan aplikacji i rozmowy.

## Testy przez lokalne HTTP

| Próba | Wynik |
|---|---|
| Panel i stan serwera Walidatora | OK |
| Panel i stan serwera MUZ | OK |
| Powitanie, wzory skróconego mnożenia i zapytanie o wykres w obu modułach | 6/6 |
| Walidator: całka z x² od 0 do 3 | 9 |
| MUZ: odczyt widoku budżetu | HTTP 200, odpowiedź JSON |
| Panel TSI: Chronoproces i weryfikacja sumy SHA-256 pliku WorkflowRunner | OK w poprzedniej próbie wydania |

Chronoproces działa w panelu TSI dla pojedynczego kroku odczytu. Rutynowe ścieżki rozmowy, obliczeń i budżetu działają przez dotychczasowe usługi. Użyto wag 1.3. Trening i wdrożenie na tsihub.pl pozostają otwarte.

Nieczytelny katalog rdzenia MUZ na H: uzupełniono z lokalnej kopii tego samego wydania. Sumy SHA-256 plików panelu, asystenta i metadanych paczki MUZ zgadzały się.
