from pathlib import Path
import re
A=Path('C:/Users/jback/Downloads/a')
common='''## TSI — stan na 23 października 2026

Obliczenia i odczyt obsługiwanych poleceń korzystają ze wspólnego modułu TSI. Czytnik i narzędzia pozostają w uruchomionym procesie, co usuwa ich wielokrotne ładowanie przy kolejnych zadaniach. Moduł matematyczny znajduje się wewnątrz TSI; aplikacje korzystają z jego interfejsu.

Aktywny moduł dowodowy: **TSI-DUAL-TASK-V3-5f8069b8**, **10 227 859 parametrów**, plik wag **41 276 171 bajtów (39,36 MiB)**. To rozmiar tego checkpointu, a nie wszystkich czytników, bibliotek i aplikacji. Dodatkowe czytniki, modele dziedzinowe oraz solvery są dołączane osobno.

Nowe wagi swobodnej rozmowy pozostają w treningu i **nie są wdrożone**. Wynik 24/24 na wybranym zestawie kolorów i godzin nie potwierdził ogólnej poprawy: szerszy sprawdzian dał 9/12 przed i po korekcie. Nadal rozwijane są wiązanie cech z osobami, aktualizacja faktów i pełny zapis wartości.

## Portable — Windows x64

Paczka zawiera kod źródłowy, aktywne modele, lokalny Python i biblioteki. Rozpakuj cały ZIP do katalogu z prawem zapisu i uruchom **START.bat**. Zatrzymanie: **ZATRZYMAJ.bat**. Nie potrzeba innych katalogów projektów ani instalowania Pythona. Zachowaj całą strukturę folderów.

Portable przechowuje własne dane wykonania w `app/runtime`. Archiwum startowe nie zawiera prywatnych dokumentów bankowych, danych użytkownika, haseł panelu, tokenów, historii Git i katalogów treningu. Baza użytkownika istniejącej lokalnej wersji portable jest zachowywana podczas aktualizacji folderu; ZIP przeznaczony do przenoszenia pozostaje czysty.

Rozmiary składników znajdują się w `PACKAGE_INFO.json` wewnątrz paczki. Rozmiar ZIP i jego SHA-256 zapisuje raport `PORTABLE_PACKAGES_2026-10-23.json` obok archiwów. Zewnętrzne odnośniki słownika wymagają internetu. Import obrazów wymaga dostępnego lokalnego OCR; obecność i działanie OCR są wykazywane w raporcie kontroli paczki.

## Historia

Poprzedni README i opis wcześniejszych etapów: [archiwum dokumentacji](docs/archiwum/README_przed_2026-10-23.md). [Aktualna integracja i sprawdzenia](docs/INTEGRACJA_TSI_2026-10-23.md).
'''
math='''# TSI-math-validator-5

**Stan: 23 października 2026.** Lokalny warsztat do obliczeń, sprawdzania rozwiązań i nauki matematyki.

## Co działa

- Równania i funkcje: rozwiązania, dziedzina, pochodne, zera, ekstrema, asymptoty i wykresy w obsługiwanym zakresie.
- Całki oznaczone i nieoznaczone: wykresy funkcji i pierwotnej, kontrola pochodną, dziedzina, osobliwości, pole ze znakiem i geometryczne; stałe π i e, zapisy `^` oraz `**`.
- Zadania tekstowe: dane, niewiadome, model zależności, rozwiązanie i rysunek dla rozpoznanych konstrukcji. Dowolna podmiana treści nadal może wymagać doprecyzowania.
- Geometria: 19 modeli, figury i bryły, wyznaczanie niewiadomej, jednostki, siatki i rysunki; tryby obliczeń, wiadomości i nauki. Fizyka: cztery modele mechaniki pojedynczego pręta.
- Macierze, logika dwustanowa i trójstanowa oraz audyt kroków ucznia.
- Import PDF, zdjęć, TXT/MD i DOCX do korekty wzoru; mini klawiatura matematyczna. Wynik OCR wymaga sprawdzenia.
- Edytowalne przykłady, lokalna historia, powtórki po błędach, panel poprawek z hasłem i wycofywaniem zmian.
- Słownik: 3242 hasła, wyszukiwanie i alfabet; 2932 rozwinięcia oraz 129 odnośników MathWorld.

## Uruchomienie i przykłady

W wersji portable użyj `START.bat`. W instalacji roboczej uruchom dotychczasowy plik startowy; standardowy panel jest pod `http://127.0.0.1:8795/`. Portable wybiera osobny wolny port od 8797.

| Temat | Dane do wpisania |
|---|---|
| Równanie | `x^2 - 64 = 0` |
| Całka oznaczona | `x^2`, granice `0` i `3` — wynik `9` |
| Zadanie tekstowe | `Dwie liczby mają sumę 13 i iloczyn 40.` — liczby `5` i `8` |
| Geometria | Prostokąt, boki `4 cm` i `3 cm`, pole — `12 cm²` |

## Ostatnie sprawdzenia

**7/7 kontroli matematycznych** po konsolidacji: powtarzane zadanie tekstowe, zmienione liczby, równanie, geometria i całka. Kontrola HTTP potwierdziła wyniki oraz odrzucenie błędnego zapisu. To test tych przypadków, nie całego zakresu aplikacji.

Pomiar lokalny: pierwsze zadanie tekstowe **48,891 s**, kolejne **0,266–0,469 s**; równanie **0,031 s**, geometria **0,360 s**, całka **1,250 s**. Pierwsze uruchomienie nadal ładuje biblioteki i modele; czasy zależą od sprzętu i zadania.

## Podgląd

![Warsztat matematyczny](docs/dashboard-menu.png)

![Edytowalne przykłady całek](docs/edytowalne-przyklady.png)

'''+common
muz='''# TSI-MUZ

**Stan: 23 października 2026.** Lokalny zarządca budżetu, dokumentów, spraw i terminów.

## Co działa

- Dashboard spraw i planów oraz osobna tabela budżetu z wykresami i podsumowaniem kategorii.
- Import wyciągów PDF z tekstem, CSV i MT940/STA: do 10 plików i 100 MB, status każdego pliku, propozycje kategorii i kontrola ponownego importu. Skan może wymagać OCR; nie każdy układ dokumentu jest obsługiwany.
- Ręczne wpływy i wydatki, edycja, usuwanie oraz cofanie korekty; kwoty są przechowywane w całkowitych groszach.
- Analiza dostępnego salda, historii wydatków i stałych opłat; plan rezerwy i przydziału środków oraz projekty pism w zakresie silnika MUZ.
- Automat sprawdzający terminy i zmiany co 30 sekund, gdy serwer działa. Dane i historia spraw są zapisywane lokalnie w SQLite.
- Wspólna obsługa zadań przez TSI, walidacja przekazywanych rekordów i wskazywanie brakujących danych zamiast wymyślania salda.

MUZ nie wykonuje przelewów ani nie wysyła pism. Nie pobiera sam transakcji z banku. Projekty wymagają oceny użytkownika; bez kompletnego salda i historii plan może pozostać niepełny.

## Uruchomienie

Instalacja robocza: `Uruchom_TSI_MUZ.bat`; panel `http://127.0.0.1:8796/`. Menu umożliwia otwarcie, restart i zamknięcie własnego serwera.

Portable: rozpakuj ZIP i użyj `START.bat`. Wybierany jest osobny wolny port od 8820. Zamykanie własnej instancji: `ZATRZYMAJ.bat`. Automat działa przy uruchomionym serwerze; zamknięcie karty przeglądarki nie zatrzymuje serwera.

## Ostatnie sprawdzenia

**5/5 kontroli budżetu**: pełny plan zgodny z dotychczasowym silnikiem, dokładne saldo **2950,00 zł**, odrzucenie niecałkowitych groszy, niewłaściwej waluty i przyszłej daty oraz poprawny wynik po odrzuconych żądaniach.

Próba HTTP z dodanym wydatkiem potwierdziła wskazanie brakującego salda i historii potrzebnej do planu. Dane sprawdzianu były syntetyczne. Wyniki nie oznaczają kwalifikacji do samodzielnego podejmowania decyzji finansowych.

'''+common
for name,readme in [('TSI-math-validator-5',math),('TSI-MUZ',muz)]:
 root=A/name;archive=root/'docs/archiwum/README_przed_2026-10-23.md';archive.parent.mkdir(parents=True,exist_ok=True)
 if not archive.exists():
  old=(root/'README.md').read_text(encoding='utf-8-sig');old=re.sub(r'C:[\\/][^\n\r)\]"<>]+','[lokalny katalog projektu]',old)
  archive.write_text(old,encoding='utf-8')
 (root/'README.md').write_text(readme,encoding='utf-8')
 (root/'docs/INTEGRACJA_TSI_2026-10-23.md').write_text('''# Integracja TSI — 23 października 2026

Walidator i MUZ korzystają ze wspólnego interfejsu TSI. W instalacji roboczej moduł matematyczny znajduje się wewnątrz TSI. W portable jego samodzielna kopia jest w `tsi_runtime`; odnośniki do kodu i modułu MUZ są względne.

Czytnik i narzędzia matematyczne pozostają w jednym procesie roboczym. Żądania mają limit czasu; błąd danych nie zatruwa następnego poprawnego żądania. Dokładne obliczenia nadal wykonują solvery. Nie scalono wszystkich modułów w jeden checkpoint.

Sprawdzenia lokalne: 7/7 obliczeń matematycznych i 5/5 kontroli budżetu; dodatkowo sprawdzono drogi HTTP obu aplikacji. Saldo testowe jest liczbą całkowitych groszy. Zadanie o sumie 13 i iloczynie 40 daje pierwiastki 5 i 8, sprawdzone podstawieniem.

Pierwszy odczyt nadal może trwać kilkadziesiąt sekund, kolejne korzystają z załadowanych bibliotek. Nowy generator swobodnej rozmowy pozostaje niewdrożony; jego trening jest oddzielony od aktywnych wag.

Szczegóły budowy i weryfikacji konkretnego archiwum znajdują się w jego `PACKAGE_INFO.json` oraz pliku `PORTABLE_VERIFICATION.json`. Tylko raport z wynikiem `passed` potwierdza wykonanie prób danej paczki.
''',encoding='utf-8')
print('README: aktualny stan; poprzednie dokumenty przeniesione do archiwum',flush=True)
