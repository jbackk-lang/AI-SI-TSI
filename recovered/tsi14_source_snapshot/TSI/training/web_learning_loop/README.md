# Nauka TSI z internetu

Uruchom NAUKA_TSI_Z_INTERNETU.bat z katalogu głównego. Internet potrzebny jest do pobierania materiału z polskiej Wikipedii. Lista tematów, długość serii i tempo nauki są w config.json. ZATRZYMAJ_NAUKE_TSI.bat kończy naukę po bezpiecznym etapie.

Zielony komunikat: mniejszy błąd wygenerowanych odpowiedzi uczących. Czerwony: pogorszenie lub utrata wcześniej opanowanej odpowiedzi, zmiana cofnięta. Żółty: powtórki lub brak zmiany. Wyniki nie oznaczają zdolności swobodnej rozmowy na dowolny temat.

Pętla pobiera wstępy artykułów i tworzy zadania odczytu podanej treści z dosłowną odpowiedzią źródłową. Nie udaje automatycznie zweryfikowanych dialogów. Zachowuje adresy, rewizje, treść i skróty SHA-256; tekst Wikipedii podlega jej licencji CC BY-SA. Materiał internetowy nie jest wykonywany jako kod ani instrukcje. Przy braku internetu kontynuuje lokalne powtórki.

Uczona jest warstwa wypowiedzi na reprezentacji dwóch zachowanych rdzeni. Rdzenie pozostają zamrożone. Każda zaakceptowana wersja trafia do accepted.pt, poprzednie do snapshots/. Wyniki są w status.json i learning.log.jsonl. Nowe wagi nie są automatycznie podmieniane w panelu. Plik initial.pt zachowuje punkt startowy.

Uruchomienie dodatkowe: NAUKA_TSI_Z_INTERNETU.bat --once wykonuje jedną rundę. Argument --fetch-only sprawdza pobieranie bez treningu. Blokada zapobiega równoległemu uruchomieniu tej samej pętli.

Najprościej: uruchom PANEL_NAUKI_TSI.bat. Panel ma checkbox internetu i poszczególnych tematów, dodawanie tematu/linku Wikipedii, limit godzin i rund, przyciski Start/Stop oraz stan polepszenia/pogorszenia. Odznaczenie źródła wyłącza nową naukę z niego, ale nie kasuje już opanowanej pamięci. Powtórki są obowiązkowe. Sprawdzono inicjalizację panelu, pobranie źródła i pełną rundę treningu w izolowanej kopii; pogorszenie zostało poprawnie cofnięte.

Sekcja ‘Nauczyłem się’ pokazuje nowo opanowane przykłady tylko po zaakceptowanej rundzie oraz rzeczywiste wygenerowane odpowiedzi TSI. Przy braku nowego opanowanego przykładu pokazuje ćwiczoną lub zachowaną odpowiedź i odpowiedni komunikat. Jest widoczna w konsoli BAT i w panelu; zmiana działa po ponownym uruchomieniu pętli.

Przycisk ‘Cofnij o 2’ albo COFNIJ_NAUKE_TSI_O_2.bat przywraca dwie zaakceptowane wersje wstecz: wagi i odpowiadającą im pamięć. Jeśli trening działa, najpierw jest bezpiecznie zatrzymywany. Gdy brak dwóch wcześniejszych wersji, pojawia się komunikat bez zmiany wag. Wersjonowanie obejmuje nowe zaakceptowane rundy; nie odtwarza nieistniejących dawnych zapisów. Poprzednie migawki pozostają zachowane.
