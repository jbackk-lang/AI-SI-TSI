# Lokalne repozytorium z kodem

Uruchamianie z tego katalogu: `python run_tsi.py samples/request.json`. Wynik i wykres zapisują się w `runtime/last_task`. Można wskazać inny plik żądania i `--output-directory`. Skrypt ustawia katalog roboczy, więc przeniesienie całego folderu nie wymaga starych ścieżek z Documents/Codex.

Wymagania zapisano w requirements.txt według użytego środowiska. Zależność sacremoses zachowano także lokalnie w vendor. Wagi i zewnętrzny enkoder są w lokalnym katalogu, lecz pominięte przez Git. Sam klon kodu bez tych plików nie uruchomi modelu. Repozytorium nie ma zdalnego adresu; nie należy dodawać go do publicznego repo dokumentacyjnego.

`code/tsi_core`: pełny bieżący kod oryginalnego TSI i jego lokalne artefakty. `code/manager`: kod wszystkich prób rozwoju menedżera i potrzebne aktywne checkpointy. `code/math_validator`: użyty walidator z jego licencją MIT. `outputs`: zachowane wyniki. Modele pośrednie menedżera i duże cache pobrań pozostają w oryginalnym katalogu pracy; to nie jest pełny backup wszystkich stanów treningu.

Zmiany przenośności obejmują ścieżki do lokalnego rdzenia, walidatora i modeli. Kontenery modeli przepisano z relatywnymi odwołaniami i nowymi SHA. Same tensory uczenia nie zostały zmienione. Oryginalnych źródeł ani aktywnej instalacji w katalogu pracy nie przenoszono i nie modyfikowano.

Aktualny wariant wybiera `code/manager/active_manager.json`, poprzednik jest w jego polu rollback. Cofnięcie polega na przywróceniu tego poprzedniego manifestu; jego pliki i sumy zachowano w pakiecie.

HerBERT: Mroczkowski, Rybak, Wróblewska, Gawlik / Allegro / IPI PAN, CC BY4.0; oryginalna karta i atrybucja pozostają przy wagach. Lokalne dodatki: odczyt celu, dostrojenie dwóch górnych warstw i łączenie ocen. Starsze skrypty badań mogą zawierać historyczne ścieżki; przenośny punkt wejścia i aktywny graf modeli są sprawdzane oddzielnie. Nie uruchamiaj dawnych pętli jako instalatora.

## Dashboard

`python dashboard_server.py` uruchamia panel pod adresem http://127.0.0.1:8795 . Skrypt `Uruchom_panel_TSI.bat` otwiera przeglądarkę i uruchamia serwer. Nasłuch jest wyłącznie lokalny. Pierwsze zadanie wczytuje modele i może potrwać dłużej; kolejne korzystają z tej samej instancji. Aby zamknąć serwer, użyj Ctrl+C w jego terminalu. Przyciski symboli działają w polu wyrażenia.
