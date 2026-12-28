# Rozpoznawanie pytań o czas — 2026-10-19

Wdrożono uczoną macierz żądanego pola (godzina, data, dzień tygodnia, data z godziną) oraz odniesienia (wczoraj, dziś, jutro). Model GRU kontynuował trening z własnego enkodera TSI na 1138 przykładach: 18 + 36 epok. Wagi głównego rdzenia H512 pozostają bez zmiany. Kwantowana pamięć dialogu nadal działa.

Rozpoznanie bieżącego pytania wyprzedza wcześniejszą klasyfikację rozmowy. Wykonawca korzysta z zegara systemowego w Europe/Warsaw. Jawne macierze pojęć pola oraz odniesienia czasowego niezależnie ograniczają wynik sieci; sprzeczność lub zbyt mała pewność wywołuje doprecyzowanie. Nie jest to samo swobodne wnioskowanie sieci.

Ocena surowej sieci: 196/249 poprawnych macierzy. Po kontrolach: 90 zatwierdzonych, 0 błędnych w tym zestawie; pozostałe nie zostały zatwierdzone przez tę ścieżkę. Zestawy nie współdzielą identycznych tekstów z treningiem, jednak wyniki kontroli były analizowane podczas rozwoju walidatora — to zestaw rozwojowy, nie niezależny końcowy audyt.

16 kontroli dialogu i odmowy nieuprawnionego odczytu czasu, 25 testów zachowania wcześniejszych możliwości. Pytania o terminy wydarzeń wymagają źródła lub doprecyzowania. Zakres ograniczony; nie dowodzi ogólnego rozumienia dowolnego pytania.
