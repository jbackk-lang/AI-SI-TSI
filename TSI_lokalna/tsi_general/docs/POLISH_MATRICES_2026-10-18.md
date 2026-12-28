# Matryce polszczyzny i kontroler znaczenia — 18 października 2026

## Aktualny stan

Połączono wspólną matrycę słownika TSI z lokalnym analizatorem i słownikiem fleksyjnym Morfeusz/SGJP 1.99.15. Ręczne listy odmian kilku imion usunięto z czytnika. Odmianę analizują rzeczywiste dane słownika; dostępne alternatywy pozostają zachowane. SJP zachowano jako dodatkową starszą bazę lematów, nie jako źródło przypadków — ta baza ich nie zawiera.

Osobna warstwa sterująca dzieli tekst na obsługiwane zdania i stosuje reguły przypadków, uzgodnień, rekcji oraz kontroli zgodności odpowiedzi ze źródłem. Nowe analizy trafiają też do wyszukiwania w pamięci i odczytu dokumentów. W dziale „Słownik i budowa zdań” zdania rozpoznane przez nowy kontroler nie są już odrzucane tylko dlatego, że nie pasują do starego zasobu form dotyczącego pudełka. Dotychczasowe obsługiwane polecenia tej warstwy zachowano.

## Rzeczywiste macierze reguł

| Macierz | Wymiar | Zastosowanie |
|---|---|---|
| Czasownik × przypadek dopełnienia | 58 × 7 | Rekcja w opisanych schematach |
| Czasownik × cechy ról | 58 × 3 | Wymagane dopełnienie, dopuszczony odbiorca, wymagane „się” |
| Przyimek × przypadek | 16 × 7 | Ograniczanie analiz fraz przyimkowych |
| Przekształcenie przy przeczeniu | 7 × 7 | Biernik dopełnienia przechodzi w dopełniacz; pozostałe przypadki pozostają |
| Część mowy × rola | 10 × 8 | Dopuszczalne funkcje składników |
| Analiza formy × cechy gramatyczne | Zmienny | Przypadek, liczba, rodzaj, osoba, czas, tryb, aspekt, stopień |

Przykład kolejności kolumn: `[nom, gen, dat, acc, inst, loc, voc]`.

- „książkę” jako biernik: `[0,0,0,1,0,0,0]`.
- Wymaganie czasownika „dawać”: `[0,0,0,1,0,0,0]`.
- Iloczyn wektorów wynosi 1: zgodność przypadku.
- Po przemnożeniu wymagania przez macierz przeczenia otrzymujemy `[0,1,0,0,0,0,0]` — dopełniacz, np. „nie daje książki”.

Takie przekształcenie stosuje się w opisanej konstrukcji dopełnienia, nie do każdego wyrazu w zdaniu. Liczba i rodzaj mają własne wektory; uzgodnienie wymaga zgodności odpowiednich cech. Nieznana cecha daje brak potwierdzenia, nie automatyczną akceptację.

[Pełne wartości macierzy](../data/grammar_rule_matrices.json) są eksportem rzeczywistych macierzy tworzonych i stosowanych w programie. Źródłowe definicje: `data/polish_grammar_rules.json`. Test porównuje eksport z działającą klasą. Polecenie „Pokaż macierze reguł” udostępnia je również w panelu.

Podział zdania, zakres przeczenia, warunki i niejednoznaczność nadal wymagają kontrolera i reguł logicznych. Nie oznacza to sprowadzenia całego języka do jednego liniowego układu równań ani do kwantowego solvera.

## Co jest kontrolowane

- Siedem przypadków, liczba i rodzaj; osoba, tryb, czas i aspekt czasownika; stopień przymiotnika/przysłówka — w analizach słownikowych.
- Podmiot i orzeczenie: zgodność liczby, a w obsługiwanych formach przeszłych także rodzaju.
- Rzeczownik z przymiotnikiem: zgodność przypadku, liczby i rodzaju; określenia są zachowywane w treści ramy znaczenia.
- Rekcja w 58 opisanych schematach czasowników, celownik odbiorcy oraz wymagania 16 przyimków.
- W obsługiwanych zdaniach role wynikają z przypadków. Przykład „Oskarowi książkę daje Alicja” daje wykonawcę Alicję i odbiorcę Oskara.
- „Czytała” nie dowodzi „przeczytała”; „może wysłać” nie oznacza, że wysłała; zdanie warunkowe nie dowodzi spełnienia warunku.
- Zmiana wykonawcy, odbiorcy, obiektu, liczby, określenia, przeczenia, czasu lub warunków może odrzucić proponowaną odpowiedź.
- Sprzeczności są sprawdzane przy zachowaniu czasu, miejsca i warunków. Różne dni nie są automatycznie uznawane za sprzeczność.
- Kontrola wybranych reguł zapisu: pary nawiasów i cudzysłowów, odstępy przy interpunkcji, wybrane przypadki zapisu „nie” z osobową formą czasownika. Komunikaty wskazują wiersz i kolumnę. Nie wykonuje się automatycznych poprawek.

## Jak korzystać

1. `Przeczytaj: Alicja daje zieloną książkę Oskarowi.`
2. `Komu Alicja daje zieloną książkę?`
3. `Czy Oskar daje zieloną książkę Alicji?`
4. `Pokaż zależności`
5. `Pokaż macierze reguł`

Pozostałe polecenia:

- `Odmień: książka`
- `Analizuj odmianę: książki`
- `Sprawdź zdanie: Anna daje książka Markowi.`
- `Sprawdź zapis: Anna czyta (książkę].`
- `Sprawdź znaczenie:` i w kolejnych wierszach `Źródło: …` oraz `Odpowiedź: …`.

Pomoc i przykłady pozostają w tym samym panelu. Szczegóły są pod rozmową. Poprawiono też ich wysokość na telefonie, aby rozwinięty JSON nie zajmował całego pola historii.

## Sprawdzenie

Końcowa pełna regresja: **167/167 testów**, 203,71 s. Obejmuje nowe macierze i przypisania ról, morfologię, pisanie oraz dotychczasowe narzędzia, dokumenty, pamięć, HTTP i rzeczywisty rdzeń H512. Eksport macierzy jest porównywany z obliczeniami działającego programu.

Ręcznie przejrzano 26 rzeczywistych wypowiedzi w 10 krótkich rozmowach. [Pełny zapis](POLISH_MEANING_TRANSCRIPT_2026-10-18.md), [JSON z danymi](POLISH_MEANING_REVIEW_2026-10-18.json). Odpowiedzi obejmują role, zmianę szyku, negację, aspekt, możliwość, warunek, sprzeczności, odmianę i pozycje błędów pisania. Kontrolę kierowania i uproszczony dawny analizator sprawdzono oddzielnie; sama odpowiedź serwera nie stanowi kryterium zaliczenia.

W przeglądarce sprawdzono sześć kolejnych poleceń, wysyłanie Enterem, czyszczenie pola, odczyt odmiany i szczegółów, zmianę ról oraz widok o szerokości 375 px. Brak błędów JavaScript i poziomego przepełnienia. Dołączony słownik działa także w zapasowym środowisku portable. Testy i rozmowy odbywały się na osobnych danych.

## Granice

Pełny słownik odmiany nie jest pełną gramatyką ani pełnym rozumieniem języka. Obsługa zdań jest ograniczona opisanymi regułami i rekcją. Nadal nierozstrzygnięte pozostają m.in. strona bierna, złożone czasy i tryby, konstrukcje liczebnikowe, część zdań złożonych, zależności rzeczownik–rzeczownik, zaimki wymagające wskazania osoby oraz znaczenia zależne od kontekstu. Słownik zachowuje homonimy; nie wybieramy najwygodniejszego odczytu tylko dlatego, że jest częstszy. Przykład „Koty lubią psy” może pozostawić niejednoznaczne role.

Kontrola odpowiedzi oznacza zgodność rozpoznanych relacji z podanym tekstem, nie potwierdzenie prawdziwości informacji o świecie. Części nieodczytane nie stają się dowodem. Nieznany wyraz nie jest automatycznie błędem ortograficznym. Kontrola zapisu obejmuje wybrane reguły, nie całość norm RJP.

Rdzeń H512 i jego wagi pozostają niezmienione. To jawny kontroler języka i źródeł. Odrzucony generator 1,8 mln parametrów nadal nie jest włączony do rozmowy. Nie użyto rozmów użytkownika do treningu.

## Źródła reguł i danych

- [Morfeusz/SGJP — opis analizy i znaczników](https://morfeusz.sgjp.pl/doc/about/).
- [Morfeusz/SGJP — licencja i autorzy danych](https://morfeusz.sgjp.pl/doc/license/en). Informacje licencyjne zachowano z pakietem i w `docs/licenses/morfeusz`.
- [ZPE — rzeczowniki i odmiana](https://zpe.gov.pl/a/wsrod-rzeczownikow/DnlcUoa5M).
- [ZPE — aspekt i tryb czasownika](https://zpe.gov.pl/a/aspekt-i-tryb-czasownika/DPyWEtI3p).
- [RJP — zasady pisowni i interpunkcji](https://rjp.pan.pl/zasady-pisowni-i-interpunkcji-polskiej-2/) oraz [komunikat z 7 listopada 2025](https://rjp.pan.pl/komunikat-rady-jezyka-polskiego-przy-prezydium-pan-z-dnia-7-listopada-2025-r/), uwzględniający aktualizację norm obowiązujących od 2026 roku. Zapisano źródła i zakres wybranych kontroli; nie skopiowano całego kodeksu do programu.
