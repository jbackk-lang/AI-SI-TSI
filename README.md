# TSI — lokalny asystent do nauki i analizy

**Wersja 1.3 · 13 listopada 2026 · Windows x64**

TSI pomaga uczyć się, porządkować informacje i sprawdzać rozwiązania w rozmowie. Możesz podać dane zadania, dopytać o wzór albo poprawić wartość w kolejnej wiadomości.

## Co oferuje pełna wersja

- **Matematyka.** Obliczaj całki, analizuj wybrane własności funkcji i sprawdzaj rozwiązania geometryczne krok po kroku.
- **Rozmowa o zadaniu.** Przy obliczaniu pola trójkąta TSI może zapamiętać dwa boki, dopytać o kąt i użyć go w kolejnej odpowiedzi. W wersji 1.3 sprawdzono przykład 7 cm, 9 cm i 30° z wynikiem **15,75 cm²**.
- **Wiedza i pamięć.** Korzystaj z lokalnego słownika, definicji i historii rozmowy. Dostępne funkcje zależą od rodzaju pytania i podanych danych.

## Demo i pełna wersja

| Wydanie | Rozmiar | Jak uruchomić |
|---|---:|---|
| Demo 1.3 | ok. 2,0 KB | Pobierz [START.html](https://raw.githubusercontent.com/jbackk-lang/AI-SI-TSI/main/demo/1.3/START.html), zapisz plik i otwórz go w przeglądarce. |
| Pełne 1.3 | ok. 4,55 GB | W lokalnym zestawie 1.3 otwórz `Pełne/TSI`. Skopiuj cały folder na lokalny dysk i uruchom `START.bat`. |

Demo odtwarza trzy gotowe dialogi o definicji, całce i niepewności. Działa bez instalacji i bez serwera. Pełna paczka zawiera Pythona i modele. Panel otwiera się w przeglądarce, a serwer można zamknąć przez `ZATRZYMAJ.bat`. Podane rozmiary dotyczą plików w folderach wydania.

## Informacja o dostępności pełnego kodu projektu

Ze względu na ograniczenia finansowe nie mam obecnie możliwości udostępnienia pełnego kodu źródłowego projektu TSI 1.4 w tym repozytorium.

Projekt obejmuje rozbudowaną strukturę kodu, modułów, modeli, wag i pozostałych zasobów, których kompletna publikacja wymaga odpowiednich możliwości technicznych i finansowych. W obecnej sytuacji nie jestem w stanie zapewnić takiego transferu i utrzymania wszystkich plików.

Repozytorium będzie zatem udostępniać dostępne materiały, dokumentację, historię rozwoju, opisy architektury oraz wybrane elementy implementacji.

**Brak pełnego kodu w repozytorium nie oznacza, że projekt jest niekompletny lub że jego rozwój został zakończony.** Pełna wersja TSI 1.4 istnieje poza tym repozytorium, a jej udostępnienie pozostaje uzależnione od możliwości technicznych i finansowych.

Dziękuję wszystkim osobom zainteresowanym projektem za zrozumienie.

## Sprzęt i połączenie

- **Windows x64** i przeglądarka z obsługą JavaScriptu. Uruchomienie i rozmowę testową sprawdzono na komputerze z **Intel Core i5-3470T**.
- **8 GB RAM**, lokalny SSD i **co najmniej 6 GB wolnego miejsca** to zalecenie na start. Formalnego minimum RAM jeszcze nie zmierzono.
- Podstawowe funkcje działają lokalnie. Wyszukiwanie online i zewnętrzne usługi wymagają internetu.

[Archiwalny opis i wcześniejsze wydania](docs/README-przed-wersja-1.3.md)
