# TSI — stan po dalszym treningu, 2026-10-19

Wdrożono mniejszy model audytu TSI-AUDIT-INTENT-a370a3d5 (145890 parametrów). Na nowym wspólnym teście szyku i modyfikatorów: poprzedni model 4/20 próśb i 2 błędne uruchomienia, nowy 17/20 i 0 błędnych uruchomień na 32 innych poleceniach. Kontrola wcześniejszych próśb: 30/32, 0 błędnych uruchomień na 48 innych poleceniach. Większy model nie wygrał: 16/20 oraz dodatkowy błędny alarm w kontroli zachowania wcześniejszych umiejętności. To pojedyncze porównanie przy wspólnych danych, ziarnie i budżecie epok, nie ogólne twierdzenie o pojemności modeli.

Poprawiono edycję tekstu po Przeczytaj: zmiana dotyczy źródła zamiast komunikatu potwierdzającego odczyt. Sprawdzono aktualizację odbiorcy, cofnięcie zmiany i wersjonowanie. Szerszy test rozmów: 12/14 przed poprawką, 14/14 po niej.

Audyt zapisuje rzeczywiście wykonane polecenie narzędzia i ponawia także surowe wyrażenia, np. 2/7. Porównuje skrót całego wyniku obliczeń, w tym danych wykresu, oraz oryginalny wynik przed zmianą języka. Wykryta rozbieżność danych pozostaje nierozstrzygnięta, nawet przy identycznym podpisie wykresu.

Dla analizy sygnałów wytrenowano osobną głowicę: 3909 parametrów, pięć pojedynczych rodzin, 2500 przykładów treningowych. Nowy syntetyczny test 1000 okien: 97,2% trafności; okresowość 175/200, stabilny/szum 197/200. To nie są wyniki na rzeczywistych pomiarach. Próba 100 mieszanin trendu, impulsu i okresowości ujawniła nadmierną pewność jednej klasy (100/100 trend), dlatego moduł pozostaje w archiwum eksperymentów i NIE jest włączony w panelu produkcyjnym.

Następny krok: wieloetykietowy trening sygnałów z niezależnymi ocenami trendu, skoku, impulsu i okresowości; mieszane okna, kontrola niepewności i potem dane rzeczywiste. Nie stroić progów na końcowym teście. Przygotowany kod panelu i modelu zachowano do kontynuacji, bez publikacji jako gotowy analizator.

W partii przeszły zestawy: 31 kontroli audytu, 25 regresji, 12 API, 14 szerszych rozmów, 13 odtwarzania i edycji oraz 5 porównania danych wykresu. Główny rdzeń i jego wagi pozostają bez zmian.
