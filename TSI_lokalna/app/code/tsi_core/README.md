# timderSI (TSI) — aktualny stan na 13 października 2026

TSI to lokalny, uczony system wiążący nazwy z wartościami i wykonujący operacje logiki trójstanowej. Rozwijana warstwa językowa rozpoznaje polskie polecenia oraz ich argumenty. Kod, wagi i bazy pozostają lokalnie; to repozytorium udostępnia dokumentację.

## Aktualizacja badań - 13 października, ochrona poprawnych interpretacji

System nadal nie jest gotowy do ogólnego rozumienia poleceń. Pamięć i logika pozostają zamrożone. Najsilniejszy zachowany kandydat `word_operator_control_50` ma 72 641 parametrów parsera, łącznie 186 729 przy jednokrotnym liczeniu pamięci. Nie został automatycznie wdrożony. Starsza tabela poniżej opisuje wcześniejszy wybrany zestaw.

Nowy eksperyment z uczonymi relacjami między słowami dodał 12 008 parametrów warstwy językowej. Poprawił część interpretacji TRAIN, ale powodował utraty wcześniejszych umiejętności. Porównanie z wariantem bez tych relacji nie wykazało przewagi w pełnych interpretacjach. Modele zachowano oddzielnie; eksperyment nie potwierdził skutecznej naprawy.

Następnie zamrożono reprezentacje i uczono tylko 295 parametrów wyjściowych z twardymi ograniczeniami chroniącymi poprawne interpretacje TRAIN. Ochronę rozszerzono z 899 do 1039 przypadków o 140 nowych przykładów treningowych, w tym 53 z nazwami zawierającymi znaki spoza ASCII. Minimalna korekta marginesów usunęła wykrytą niestabilność numeryczną na granicy remisu. W trzech sprawdzonych sposobach obliczania wektorów słów zachowano wszystkie 1039 chronionych przypadków i uzyskano 18 nowych poprawnych interpretacji TRAIN. Nie używano etykiet TEST do uczenia ani solvera przy odpowiadaniu.

Ta ochrona nie jest dowodem generalizacji. W wcześniejszym ujawnionym teście 750 przypadków kandydat przed korektą numeryczną tracił 4 poprawne interpretacje i zyskiwał 2. Nowy test z innymi nazwami i formami poleceń dał 743/750 poprawnych interpretacji oraz odpowiedzi dla źródła i obu kandydatów: bez zysków i strat. To ograniczone sprawdzenie, nie końcowy niezależny test gotowości. Próba nie uzasadnia wdrożenia ani kolejnej podobnej serii epok.

Szersza diagnoza wykazała, że korekta argumentów oparta wyłącznie na 32 cechach nowej gałęzi nie spełnia wszystkich badanych ograniczeń TRAIN, natomiast dostępne już cechy kontekstu 128 i ich połączenie z nową gałęzią pozwalają je spełnić. To ograniczenie konkretnego odczytu, nie całej sieci. Połączony odczyt naprawił 154 pełne interpretacje TRAIN bez utraty 1039 chronionych przypadków, przy niezmienionym operatorze. Na kolejnym teście 750 przypadków źródło uzyskało 628 poprawnych odpowiedzi i 548 interpretacji, a kandydat 639 i 577: zyskał 40 poprawnych interpretacji, ale utracił 11. Nie został wdrożony. Korekta nie zwiększyła całkowitej normy wag odczytu; sama wielkość wag nie tłumaczy więc regresji. Część wcześniej poprawnych pojedynczych odczytów TRAIN pozostawała poza ochroną pełnych interpretacji.

Dalszy krok wymaga diagnozy tego, które błędy można poprawić przy zamrożonych reprezentacjach i zachowaniu wcześniejszych umiejętności. Wszystkie wagi i stany zachowano. Chronologia znajduje się osobno w `HISTORIA_SI_2026-10-11.md`; kod, wagi i dane pozostają lokalne.

## Budowa i parametry

| Część | Architektura | Parametry |
|---|---|---:|
| Pamięć faktów | wspólny znakowy encoder nazw: dwukierunkowy GRU, szerokość 96; uczona adresowana pamięć klucz–wartość; wyjście trójstanowe | 108 725 |
| Logika | embedding sześciu operatorów i MLP 14 → 64 → 64 → 3 | 5 363 |
| Język poleceń | embedding znaków 32; dwukierunkowy GRU po 64 jednostki; siedem klas operacji i cztery granice argumentów | 42 699 |
| **Wybrany zestaw łącznie** | pamięć + logika + język | **156 787** |

Pamięć przyjmuje do ośmiu jawnych faktów, nazwy do 16 znaków oraz wartości `prawda`, `fałsz`, `nieznane`. Warstwa językowa obsługuje wejście do 160 znaków. Fakty są obecnie podawane jako uporządkowane rekordy; naturalny język służy poleceniu o tych faktach.

Konstruktor wykorzystuje rzeczywisty `TIMDRWorkflow` z TIMDR-AI-Core, z zachowaną wersją źródeł i kontraktem konstrukcji. TSI używa GRU i uczonej pamięci adresowanej. Koordynator TIMDR organizuje konstrukcję i walidację; nie przypisujemy tym warstwom równoważności z fizycznymi operatorami TIMDR.

## Sprawdzone możliwości

| Zakres | Wynik | Co sprawdzono |
|---|---:|---|
| Odczyt wartości z pamięci | **2208/2208** | nowe pełne nazwy, 2–8 faktów, trzy wartości, obie kolejności faktów |
| Rozpoznanie braku podobnej nazwy | **455/480** | pytana nazwa nieobecna, różniąca się znakiem od obecnej |
| Złożenia operatorów na wartościach | **10 000/10 000** | świeże rozgałęzione drzewa głębokości 1–5, wartości dwustanowe i trójstanowe |
| Złożenia na faktach wskazywanych nazwą | **240/240** | nowe nazwy, osiem faktów, cztery operandy; część pytań o brakujący fakt |
| Cały przebieg polskiego polecenia | **251/252** | rozpoznanie polecenia i argumentów, odczyt faktów, odpowiedź; 126 znanych form i 126 nowych połączeń zwrotów |

Uczone operatory: negacja, AND, OR, XOR, implikacja i równoważność, według przyjętej logiki trójstanowej. Brak faktu ma stan `nieznane`; negacja nie zmienia go w `prawda` ani `fałsz`.

Wyniki dotyczą podanych zakresów i syntetycznych testów. Wykluczano pełne testowe nazwy z nauki w świeżych próbach; użyte już testy służą później diagnostyce. Referencyjne reguły logiczne tworzą etykiety treningu i testów. Podczas odpowiadania wynik obliczają uczone moduły neuronowe.

## Aktualne ograniczenia języka

Test 251/252 obejmował wąski zakres sformułowań. Szerszy test sześciu form i czterech rodzin nazw ujawnił nadal istotne braki:

| Rodzina nazw | Dokładne rozpoznanie operacji i argumentów | Poprawna odpowiedź |
|---|---:|---:|
| Pojedyncze litery `E`, `F` | 18/378 | 77/378 |
| Podobne nazwy numerowane | 306/378 | 299/378 |
| Polskie nazwy z diakrytyką | 108/378 | 190/378 |
| Polskie nazwy różnej długości | 135/378 | 179/378 |

Poprawna odpowiedź bez poprawnego rozpoznania polecenia może być przypadkowa. Dlatego oba pomiary są raportowane osobno. Warstwa językowa nadal wymaga nauki krótkich nazw, polskich słów i przenoszenia między sformułowaniami. Nie deklarujemy rozumienia dowolnych zdań, swobodnej rozmowy ani zagnieżdżonych poleceń w języku naturalnym. Nie ma jeszcze pełnego uczonego wyboru wielu modułów i oceny ich wyników.

## Ochrona wiedzy i stan prac

Podczas nauki języka pamięć faktów i logika pozostają zamrożone. Ich niezmienione pliki wag potwierdzono sumami SHA-256. Każdy krok treningu jest zapisywany wraz ze stanem optymalizatora i generatorów losowych. Najlepsze wersje są przechowywane osobno; pogarszające się próby nie zastępują ich.

Wariant logiki z 16 wymiarami pamięci pośredniej jest zbudowany i zachowany. W sprawdzonych złożeniach nie wykazał przewagi poprawności nad mniejszym modułem. Nowa wiedza i kolejne moduły mają być weryfikowane przed utrwaleniem w chronionej pamięci.

TSI pozostaje kandydatem lokalnym w rozwoju. Dotychczasowa aplikacja SI i jej starsze wagi są zachowane osobno. Trwa dalsza nauka i monitoring; uruchomienie procesu nie oznacza gotowości całego systemu.

## Możliwe zastosowania po walidacji

Najbliższy zakres zastosowań to lokalna pamięć nazwanych faktów, kontrola reguł z jawnym stanem niepewności oraz niewielki uczony kontroler współpracujący z osobnymi modułami. Testy nie potwierdzają jeszcze niezawodności produkcyjnej ani zastosowań wymagających wysokiej pewności.

## Historia

[Historia procedur, pomiarów i zmian](HISTORIA_SI_2026-10-11.md) pozostaje osobnym dokumentem. README przedstawia aktualny stan i potwierdzone wyniki; wcześniejsze modele oraz przerwane eksperymenty nie są bieżącymi możliwościami TSI.

## Aktualny rozwój języka — 13 października 2026

Praca i nadzór zostały wznowione na polecenie użytkownika. Wszystkie źródła, kandydatury i stany uczenia zachowano. Nie wdrożono eksperymentalnych parserów; gotowość nadal wymaga niezależnej walidacji i ochrony wcześniejszych poprawnych odpowiedzi.

Aktualne kandydatury używają słownego dwukierunkowego GRU, uczonych wskaźników argumentów, odczytu operatora z uwagą oraz dodatkowych znakowych cech słów. Parser ma **72 641 parametrów**; razem z pamięcią 108 725 i logiką 5 363 daje **186 729**, licząc wspólny encoder tylko raz. Pamięć i logika pozostają zamrożone.

| Porównanie na tym samym zestawie | Źródło | Kandydat | Ograniczenie |
|---|---:|---:|---|
| Nowe nazwy i formy, 1890 przypadków; rozszerzone odtwarzanie 2050 | 1614 odpowiedzi / 1356 interpretacji | 1780 / 1639 | bez utraty wcześniejszego poprawnego rozumienia w tej próbce; osobna retencja wykazała regresje |
| Nowe nazwy i formy, 1890 przypadków; różnorodne konteksty 2100 | 1876 / 1864 | 1881 / 1873 | 1 utracona odpowiedź i 2 utracone poprawne interpretacje zakończone poprawną odpowiedzią |
| Wcześniejszy trudny zestaw, 1890 przypadków; różnorodne konteksty 2100 względem 1950 | 1664 / 1481 | 1815 / 1709 | 12 utraconych odpowiedzi, 163 odzyskane; 3 utraty poprawnego rozumienia i 231 zysków |
| Nowe nazwy i formy oraz poprawne powtórzenia argumentów, 750 przypadków; naprawa samego odczytu | 745 / 739 | 748 / 743 | bez utrat odpowiedzi ani poprawnego rozumienia w tej próbce |
| Retencja tej naprawy, wcześniejszy trudny zestaw 1890 | 1815 / 1709 | 1816 / 1714 | 5 zysków poprawnego rozumienia bez jego utrat; 1 utracona i 2 odzyskane odpowiedzi |

Dokładna interpretacja oznacza właściwy operator i wymagane argumenty: READ i NOT mają jeden operand, pozostałe operacje dwa. Poprawne rozumienie liczymy jako dokładną interpretację zakończoną poprawną odpowiedzią. Odpowiedź zgodna z etykietą mimo błędnej interpretacji jest wykazywana osobno; jej utrata nadal pozostaje jawna. W ostatniej retencji pojedyncza utracona odpowiedź pochodziła z przypadku, w którym oba warianty błędnie rozpoznały operator.

Poszczególne wiersze dotyczą różnych zestawów i nie tworzą jednej porównywalnej serii wyników. Pełne nowe nazwy wykluczano ze śledzonych danych treningowych i wcześniejszych zamrożonych testów. Nowe całe formy mogą zawierać wcześniej znane słowa. Po ujawnieniu wyników zestaw staje się diagnostyczny; wcześniejszy trudny zestaw jest celowo używany do retencji, a nie przedstawiany jako nowy test niezależny.

### Najnowsze potwierdzone wyniki

Zachowany kandydat word_operator_control_50 na nowym zestawie 2010 przypadków uzyskał **1994 poprawne odpowiedzi i 1982 dokładne interpretacje**, wobec 1992 i 1980 dla źródła, bez utrat w tej próbce. Na wcześniej ujawnionym trudnym zestawie1890 uzyskał **1830 odpowiedzi i 1736 interpretacji**, wobec1816 i1714, także bez utrat względem bezpośredniego źródła. Różne zestawy nie stanowią wspólnej skali wyników. Kandydat pozostaje niewdrożony.

Dalsza próba ochrony aktualizacji zachowała treningowe poprawne przypadki, lecz na nowych750 pogorszyła wynik716/709→714/706: utraciła3 odpowiedzi i4 poprawne interpretacje, zyskując po jednej. Została odrzucona zgodnie z budżetem szkody. Ochrona treningu nie gwarantuje ochrony nowych poleceń.

Diagnostyczny odczyt fragmentu polecenia także nie zapewnił retencji. Na rozdzielonych treningowych parach nazw zyskał9 interpretacji, tracąc7; na rozdzielonych kombinacjach ramek zyskał24, tracąc9. Nie wdrożono wycinania tekstu ani reguł słownikowych. Ta próba dotyczy diagnozy na danych treningowych, nie nowego testu końcowego.

### Kontrola zysku i szkody

Na polecenie użytkownika stosujemy jawny wybór kandydatów według celu:

**maksymalizować zysk, przy ograniczeniu ważonej szkody do ustalonego budżetu.**

Pamięć i logika są chronione twardym zamrożeniem. Podstawowe znane polecenia i poprawne powtórzenia argumentów mają osobną ochronę. Raportujemy zyski, utraty odpowiedzi, utraty poprawnego rozumienia i kompromisy Pareto. Początkowy budżet regresji wynosi zero; nie ustalono dodatniej tolerancji. Jest to kryterium wyboru i dalszej walidacji, nie twierdzenie, że sieć sama realizuje prawo matematyczne, ani nowa wdrożona funkcja sterowania. Ostatnia kontrola przechodzi mały test bez strat, ale pojedyncza strata odpowiedzi w retencji nie spełnia obecnego zerowego budżetu.

Próba wspólnego odczytu argumentów z dodatkowymi 6306 parametrami zachowała początkowe logity dokładnie, lecz po 50 aktualizacjach nie dała przewagi ponad kontrolę; została zamknięta. Próba uczenia cech znakowych razem z naprawą odczytu również wykazała regresje. Wszystkie stany zachowano, bez podmiany źródłowych wag.

**TSI nie jest jeszcze gotowe do ogólnego użycia.** Zakres pozostaje ograniczony do pojedynczego polskiego polecenia i zewnętrznych strukturalnych faktów. Nie ma swobodnego dialogu, zagnieżdżonych poleceń naturalnojęzykowych, parsera faktów z tekstu ani pełnego arbitra jakości. Angielski frontend jest planowany, nie wdrożony. Przed aktywacją potrzebna jest niezależna walidacja, ocena konkretnych strat i backup.


### Aktualizacja13 października — większa pojemność parsera
Dodano i rzeczywiście uczono większą dwukierunkową gałąź kontekstu oraz argumentów. Parser ma248522 parametrów, łącznie362610 z jedną chronioną pamięcią i logiką. Oddzielenie operatora zachowało jego wcześniejszą funkcję. Szersza powtórka zmniejszyła utraty starej retencji, ale nie usunęła ich. Krótka próba12 kroków zachowała1493 wcześniej poprawne wskazania banku treningowego i poprawiła11; kontrola i ochrona były identyczne. Stara retencja750 bez utrat. Szerszy niezależny zestaw2010 nie potwierdził poprawy:1814 odpowiedzi w obu modelach, poprawne interpretacje1559→1557,6 utrat/4 zyski. Kandydat pozostaje badawczy, nieaktywny. Pamięć i logika zamrożone; wszystkie stany zachowane. To nie dowód wyczerpania pojemności ani dosłownej topologii trójwęzła. Zakres nadal pojedyncza operacja językowa i zewnętrznie ustrukturyzowane fakty, bez deklaracji pełnej gotowości.

Osobna większa gałąź operatora24 kroki także nie przeszła retencji: nowe2010 interpretacje2000→1997 (4 utraty/1 zysk), stare750709→704 (14 utrat/9 zysków). Argumenty pozostawały dokładnie wcześniejsze. Nie wdrożono; próba zamknięta, wszystkie stany zachowane.

Ustalony program joint50 również nie przeszedł ochrony: nowe1506 interpretacje867→880 (21 utrat/34 zyski), stare750709→700 (18 utrat/9 zysków). Nie wdrożono. Podział finalwhole zawierał nieobecne wTRAIN końcówki, więc wynik miesza transfer kombinacji i słownictwa; nie jest czystym testem kompozycji. Ten błąd projektu odnotowano, finału nie używa się do dalszego uczenia.

Końcowa replikacja V2 z poprawnym podziałem: nowe1506 interpretacje1199→1205 (0 utrat6 zysków); stara retencja750709→703 (13 utrat7 zysków). Bez wdrożenia. Dalsze podobne serie zamknięte; potrzebna nowa konkretna strategia transferu. Większa pojemność rzeczywiście była uczona, ale nie zapewniła ochrony wcześniejszych umiejętności.


Aktualizacja 14 października 2026: lokalnie aktywowano wyuczony większy rdzeń 256, krok 10150 (670250 parametrów, 784338 łącznie z jedną bazą pamięci i logiką). Na 1200 wcześniejszych i 1200 nowych wektorach każdy wynik miał niższy błąd niż poprzednia aktywna wersja; 252 porównania odpowiedzi PL/EN bez zmian. Operacje pozostają przybliżone, zakres wektorów normy 0,3–2,0. To nie dowód swobodnego rozumienia języka ani pełnej gotowości. Pamięć i logika zamrożone. Zbędne 8999 pośrednich stanów średniego rdzenia usunięto za zgodą użytkownika, odzyskując około 26 GB. Kod, wagi i dane pozostają lokalne.

14 października 2026: po konsultacji wdrożono osobny uczony wektor relacji długości. Dwa wektory wejściowe dają trzeci wektor relacji przez sieć; jawne cechy geometryczne są własnościami wejścia, nie regułą porównania ani tabelą prawdy. Dodano3328 uczone parametry, wcześniejszy rdzeń i odczyt zamrożone.600/600 nowych przykładów w zakresie treningowym;1200 dawnych wyników wektorowych i252 odpowiedzi PL/EN identyczne. Przy skali0,001 wynik62/192 — brak ogólnej gotowości. APIrelation_reply, kod/wagi lokalnie.


## 14 października — wyuczona relacja długości wektorów
Wdrożono osobny moduł rozpoznający krótszy, równy i dłuższy wektor. Wspólna normalizacja pary zachowuje stosunek długości. Po konsultacji dodano 20 kroków nauki przypadków zerowych, kontynuując optimizer i stan losowania. Wynik: 600/600 nowych przypadków, zero utrat 600 wcześniejszych poprawnych relacji, 192/192 przy każdej z dwóch sprawdzonych skal (0,001 i 4). Przypadki zerowe poprawne; para obu zer to jeden unikalny przypadek. Stare 1200 wyników wektorowych identyczne, 252 porównania polskiego/angielskiego wejścia bez zmian. Pamięć, logika i rdzeń 256 zamrożone. Decyzję podejmuje wyuczona sieć; nie dodano reguły porównywania długości. To ograniczona zdolność numeryczna, nie dowód ogólnego rozumienia języka. Raport: TSI_RELACJA_SKALA_ZERA_NAUKA.json; wdrożenie: TSI_RELACJA_SKALA_WDROZENIE.json.


## Kompozycja relacji długości — 14 października
Osobna wyuczona gałąź składa kategorie A–B i B–C. Wynik 800/800 na jednym nowym zestawie wektorów, po 200 na kategorię: krótszy, równy, dłuższy oraz niewyznaczony przez te dwie relacje. Ostatnia kategoria nie zmienia trójstanowej logiki rdzenia. Wszystkie wcześniejsze wagi zamrożone i identyczne. Udostępniono compose_relation_reply; zakres ograniczony do jakościowych relacji długości. Nie dowodzi to ogólnego rozumienia języka. Raporty TSI_RELACJE_KOMPOZYCJA_NAUKA.json i TSI_RELACJE_KOMPOZYCJA_WDROZENIE.json.


## Odczyt według roli — 14 października
Wdrożono role_frame_reply: trzy przetasowane wektory z jawnymi rolami obiektu, operacji i relacji oraz żądana rola. Uczona uwaga odnajduje wskazany pakiet. Wynik 900/900 wyborów, po 300 na rolę; 129/129 także dla identycznych payloadów. Rekonstrukcja pozostaje przybliżona: średni względny błąd 0,000819, maksymalny 0,001412. Role są dostarczanym kontekstem, nie kategoriami odkrytymi z treści. Wszystkie wcześniejsze pliki modeli identyczne; 96 nowych parametrów. Raporty TSI_ROLE_RAMKA_NAUKA.json i TSI_ROLE_RAMKA_WDROZENIE.json.


## Role połączone z rdzeniem — 14 października
vector_from_role_frames łączy gotowe moduły: uczony odczyt operacji z lewej ramki oraz dwóch obiektów, wyuczona operacja większego rdzenia, następnie relacja długości wyniku do pierwszego obiektu. Każda ramka zachowuje osobne role obiektu, operacji i relacji; operacja prawej ramki nie jest używana. Bez nowych wag. Sprawdzono 36 nowych zadań: sześć operacji i sześć przestawień lewej ramki. Wszystkie wyniki skończone, wszystkie wcześniejsze pliki modeli identyczne. Przybliżony odczyt dodaje średnio 0,01028 błędu L2 względem bezpośredniego podania tych samych wektorów (maksymalnie 0,01243). Błąd samego rdzenia zapisano oddzielnie. Raport TSI_ROLE_RDZEN_INTEGRACJA.json. To obsługa uporządkowanych ramek z jawnymi rolami, nie swobodnych poleceń językowych.


## Angielskie polecenia wektorowe — 14 października
Osobny uczony encoder wybrał poprawną operację w 72/72 odłożonych pełnych kombinacjach znanych słów. Obsługuje sześć stałych operacji i dwa osobno dostarczone wektory. Miękkie mieszanie sygnałów dawało znaczny dodatkowy błąd; zgodnie z konsultacją wdrożono wybór NN argmax i oryginalnego sygnału operacji. Sześć sprawdzonych wywołań API dało wyniki identyczne z bezpośrednim wywołaniem zamrożonego rdzenia. To ograniczony zestaw angielskich poleceń, bez gwarancji odrzucania nieznanych treści ani odczytu dowolnych nazw. Wszystkie stare modele zachowane. Raporty TSI_ANGIELSKIE_POLECENIA_WEKTOROWE.json i TSI_ANGIELSKIE_WEKTORY_WDROZENIE.json.


## Angielska kolejność argumentów — 14 października
Osobna uczona gałąź rozróżnia pierwszy minus drugi oraz drugi minus pierwszy: 36/36 na odłożonych pełnych formach znanych słów. Wyniki odpowiadały dokładnie wywołaniu tego samego rdzenia z prawidłową kolejnością. Stary klasyfikator operacji rozpoznał 34/36 nowych form, dlatego wdrożono tylko osobną metodę english_difference_order_reply, która jawnie oznacza zadanie odejmowania. Ogólny interfejs operacji pozostaje bez zmian. Wszystkie stare modele identyczne. Nie odczytuje dowolnych nazw z tekstu. Raport TSI_ANGIELSKIE_KOLEJNOSC_ARGUMENTOW.json.


## Połączenie angielskiego operatora i kolejności — wynik ograniczony
Próba dodania 390 parametrów do zamrożonych cech kolejności zakończyła się wynikiem 35/36 nowych pełnych poleceń. Kolejność rozpoznano 36/36; stare 72 wyniki zachowane bez strat. Ze 100 zaplanowanych propozycji uczenia przyjęto 90, odrzucając 10 naruszających poprawne przykłady TRAIN. Wersji nie wdrożono; budżet próby zamknięty. Działające interfejsy sześciu operacji oraz jawnego odejmowania zachowane. Raport TSI_ANGIELSKIE_OPERACJA_RESIDUAL.json.


## Relacja kierunku wektorów — 14 października
Osobna wyuczona gałąź direction_relation_reply rozpoznaje dodatnie podobieństwo, prostopadłość, ujemne podobieństwo oraz kierunek niewyznaczony przy zerowym wektorze. Wynik 800/800 na nowym zestawie, po 200 na kategorię. Dodatnie podobieństwo nie oznacza dokładnej równoległości. Zakres potwierdzony dla bezwzględnego cosinusa 0,1–1, dokładnej prostopadłości i zer; przypadki blisko granic nie zostały potwierdzone. Wnioskowanie przez NN, bez reguły znaku cosinusa. Stare modele identyczne. Raporty TSI_WEKTORY_KIERUNEK_NAUKA.json i TSI_WEKTORY_KIERUNEK_WDROZENIE.json.


## Wspólne wywołanie angielskiej akcji — 14 października
english_vector_action_reply łączy gotowe moduły: angielskie polecenie, odczyt obiektów i operacji według jawnych ról, działanie rdzenia oraz relacje długości i kierunku wyniku względem pierwszego użytego argumentu. Dwa jawne konteksty: sześć operacji albo odejmowanie z wyuczoną kolejnością. Nie używa odrzuconego modułu 35/36. Bez nowych wag. Sprawdzono 42 znane polecenia z nowymi wektorami i przetasowanymi ramkami; wszystkie wyniki skończone, pliki wcześniejszych modeli identyczne. Dodatkowy błąd L2 routingu względem bezpośredniego podania tych samych argumentów: średnio 0,00961, maksimum 0,01384. Ten pomiar nie dowodzi poprawności nowych form angielskich ani poprawności kategorii relacji na dowolnych wynikach operacji. Raport TSI_ANGIELSKIE_AKCJA_INTEGRACJA.json.


## Ograniczenie relacji na rzeczywistych wynikach operacji
Jedna ocena 192 zapisanych przykładów TRAIN przechodzących przez zintegrowaną akcję wykazała 149/192 poprawnych relacji długości oraz 173/192 kierunku. Odniesieniem był rzeczywiście zwrócony wektor i rzeczywiście odczytany pierwszy argument, nie idealny wynik równania. Najwięcej błędów wystąpiło dla obrotu: długość 1/32, kierunek 14/32. 22 przypadki kierunku miały bezwzględny cosinus poniżej 0,1, poza wcześniejszym potwierdzonym zakresem. Zintegrowane odpowiedzi relacji są oznaczone unverified_estimates_on_operation_outputs. Wagi bez zmian; wcześniejsze 800/800 na generatorach nie oznacza poprawności całego przepływu. Raport TSI_AKCJA_RELACJE_RZECZYWISTE_WYNIKI.json.


## Nauka relacji na rzeczywistych wynikach — próba niewdrożona
Jedna ograniczona próba 100 propozycji aktualizacji dwóch dotychczasowych gałęzi użyła nowego corpus wyników zamrożonego rdzenia oraz wcześniejszych i granicznych przykładów TRAIN. Ochrona poprawnych przykładów treningowych pozwoliła na 3 aktualizacje długości i 1 kierunku. Na nowych 384 wynikach długość pozostała 320/384; kierunek wzrósł z 341 do 352/384, ale utracił 4 wcześniejsze poprawne wyniki. Nie wdrożono żadnej gałęzi. Dotychczasowe modele i oznaczenie relacji jako oszacowań zachowane. Zamknięto budżet próby. Wynik nie dowodzi sam w sobie wyczerpania pojemności. Raport TSI_RELACJE_RZECZYWISTE_NAUKA.json.


## Próba zwiększenia pojemności relacji długości
Do zamrożonej gałęzi 32 jednostek dodano 96 nowych jednostek z zerowym wyjściem, zachowując początkową funkcję. Po 100 propozycjach przyjęto jedną aktualizację. Wynik na nowych 384 wynikach rdzenia pozostał 320/384, stare relacje zachowane bez strat. Pięć operacji miało po 64/64 poprawnych relacji długości; obrót 0/64, głównie małe różnice długości. Próby nie wdrożono i zamknięto dalsze zwiększanie szerokości w tej serii. Wynik nie potwierdza, że samo zwiększenie pojemności rozwiązuje tę lukę. Raport TSI_RELACJA_DLUGOSC_POJEMNOSC.json.


## Jawne obserwacje numeryczne zamiast obietnicy dokładnej kategorii
Zgodnie z końcową konsultacją zamknięto dalsze warianty uczenia drobnych granic relacji. Zintegrowana odpowiedź zawiera rzeczywistą długość pierwszego użytego argumentu, długość zwróconego wyniku i zmianę (wynik−argument)/(wynik+argument), z numerycznym minimum mianownika 1e-24. Są to obserwacje geometrii, nie deterministyczna decyzja kategorii. Kategorię nadal wybiera NN, jako niezweryfikowaną estymatę; equal_length nie jest certyfikatem dokładnej równości. Nie zmieniono znaczenia kategorii w kompozycji ani wag. Raport TSI_AKCJA_OBSERWACJE_NUMERYCZNE.json.


## Lokalny wykonawca jawnych programów wektorowych
Dodano vector_workflow.py oraz vector_workflow_example.json. Program przyjmuje nazwane wektory i jawną listę kroków: angielskie polecenie, nazwy dwóch wejść i nową nazwę wyniku. Wyniki można przekazywać kolejnym krokom. Nie interpretuje swobodnego wieloetapowego tekstu. Referencje i wartości są sprawdzane przed wykonaniem; błędny krok zatrzymuje workflow, zapis wyniku jest atomowy po zakończeniu. Zwracany ślad zawiera wybrane operacje, argumenty, wektory, obserwacje numeryczne oraz estymaty relacji. Przykład trzech kroków sumowanie→skrócenie→odwrócone odejmowanie wykonany, oczekiwane operacje i kolejność potwierdzone, wszystkie modele niezmienione. Nie zmieniano aplikacji8791 ani wag. Wynik TSI_WEKTORY_PROGRAM_PRZYKLAD.json.


## Zakres gotowego wykonawcy i dalsza nauka
Po końcowej konsultacji nie uruchomiono kolejnej sztucznej głowy rozpoznawania nieobsługiwanych poleceń. Gotowy jest ograniczony wykonawca jawnych programów wektorowych; instrukcja work/TSI/URUCHOMIENIE_WEKTOROWE.md. Cała TSI nie jest uznana za gotową: nieznane polecenia, przybliżone obliczenia i relacje graniczne pozostają ograniczeniami. Dalsza nauka potrzebuje konkretnego zastosowania lub rzeczywistych brakujących żądań.


## Pierwsze zadanie zarządcy matematycznego z wykresem
Po instalacji biblioteki zakończono rzeczywiste wywołanie math-validator-3.0: równanie 2*x−4=0 dało x=2, podstawienie rozwiązania dało resztę zero. Powstał wykres funkcji z zaznaczonym rozwiązaniem oraz dziennik stanów zadania. Wynik outputs/tsi_manager_math_first/math_task_result.json, wykres math_task_plot.png. Adapter zleca zadanie rzeczywistemu solverowi; nie jest to jeszcze wyuczony wybór narzędzia przez TSI. Nie zmieniono wag, źródeł projektów zewnętrznych ani serwera8791.


## Zatrzymanie i archiwizacja — 14 października2026
Na polecenie użytkownika zatrzymano całą pracę i ustawiono automatyzację PAUSED. Raport końcowy: `outputs/README_RAPORT_ARCHIWUM_2026-10-14.md`. Cała TSI nie jest oznaczona jako gotowa. Modele, dane i wyniki zachowane; wznowienie wyłącznie po nowym poleceniu użytkownika.
