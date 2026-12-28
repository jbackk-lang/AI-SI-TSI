from pathlib import Path
import json,shutil
W=Path(__file__).resolve().parent;D=W/'publish-readmes-20261023/TSI-math-validator-5';A=W/'course-assistant-20261024';C=W/'course-rebuild-20261024'
assert json.loads((C/'checks.json').read_text())['correct']==36
assert json.loads((C/'live-checks.json').read_text())['correct']==20
assert json.loads((A/'live-checks.json').read_text())['correct']==12
archive=D/'docs/archiwum/README_before_virtual_assistant_2026-10-24.md';archive.parent.mkdir(exist_ok=True,parents=True)
if not archive.exists():shutil.copy2(D/'README.md',archive)
for name in ['virtual-assistant-triangle.png','welcome-secondary.png']:shutil.copy2(A/name,D/'docs'/name)
report='''# Wirtualny asystent, lekcje i panel nauczyciela — 24 października 2026

## Działająca instalacja lokalna

Strona **Start** prowadzi przez działy i poziomy: podstawowy, licealny i akademicki. W menu startowym fizyka pojawia się na poziomie licealnym i akademickim. Nawigacja w działach zawiera stały przycisk fizyki. Wspólne tło, karty, pola danych, kolory trybów i przyciski oparto na panelu fizyki.

Jeden przycisk **Zapytaj TSI** otwiera okienko wirtualnego asystenta. Dawne rozmowy pod formularzami są ukryte. Do wyboru są role pomocnika, nauczyciela i narratora. Okienko zachowuje historię widoczną między stronami w tej samej karcie; nowa rozmowa ją czyści, zachowując osobną pamięć źródeł.

Po wykonaniu zadania asystent otrzymuje jego rodzaj i dane wejściowe. Potrafi omówić bieżące zadanie w równaniach, całkach, macierzach, zadaniach tekstowych, geometrii, fizyce i audycie kroków. Nie przenosi dowolnej poprzedniej odpowiedzi na nowy temat. Po zmianie danych stare obliczenie przestaje być kontekstem; pole trzeba ponownie obliczyć, by omawiać aktualny wynik.

Kliknięcie pola lub oznaczenia wybiera konkretny wymiar. Nagłówek okienka pokazuje temat i wybór, np. „Trójkąt · kąty · trzeci kąt” oraz „α (°) = 40”. Można wrócić do zakresu całego zadania. Przyciski wskazówki, wyjaśnienia, następnego kroku i wyniku korzystają z aktualnego narzędzia. Rola nauczyciela podaje najpierw wskazówki; wynik jest odsłaniany na wyraźną prośbę.

## Figury i poziomy

Przy 19 modelach figur i brył dodano podstawy nazw i części, wzory, role wielkości oraz rozróżnienie obwodu, pola, powierzchni i objętości. Poziom podstawowy prowadzi od rysunku i jednostek, licealny dodaje twierdzenia i relacje, akademicki przedstawia iloczyn skalarny, pole przez iloczyn wektorowy i wzór powierzchni parametrycznej. Nie wszystkie wzory z objaśnień są nowymi automatycznymi solverami.

Lekcja trójkąta obsługuje trzeci kąt, kąty trójkąta równoramiennego i równobocznego, trójkąt prostokątny, kąt zewnętrzny, twierdzenie cosinusów oraz kąt między niezerowymi wektorami. Dostępne są stopniowe wskazówki i sprawdzenie własnej odpowiedzi. Schemat pokazuje oznaczenia; nie udaje rysunku w skali podanych kątów.

Wybór trójkąta przełącza etap na „Figury i ich części”; wybór celu pomiarowego przełącza go na pomiary. Ćwiczenia kątowe są wiązane z własnościami figur. Bank zadań zmienia dział zgodnie z wyborem figury. Podstawy fizyki omawiają wielkości, jednostki, pole przekroju, siłę i zakres założeń modeli.

## Rozmowa o brakujących danych

„Policz kąt trójkąta” wywołuje pytanie o znane kąty, rodzaj trójkąta albo długości boków. W tym samym profilu odpowiedź „40 i 60” uzupełnia pytanie i prowadzi do 80°. Ujemne kąty, kąt zerowy, suma dwóch kątów co najmniej 180° i boki łamiące nierówność trójkąta są odrzucane. W trójkącie równoramiennym trzeba określić, czy znany jest kąt przy podstawie czy przy wierzchołku.

## Chroniony panel nauczyciela

**Nauczyciel** używa tego samego hasła co wcześniejszy panel poprawek. Jedna konsola zawiera zadania uczniów oraz poprawki i uczenie TSI. Nie zmieniano hasła użytkownika. Uczeń ma dostęp do opublikowanych ćwiczeń, nie do edycji ani ustawień treningu.

Zadanie ma dział, poziom, nazwę, treść, wskazówki i opcjonalny wzorzec odpowiedzi. Można je dodać, edytować, wycofać i przywrócić. Zmiany wersji chronią przed nadpisaniem zadania edytowanego w drugim oknie. Wzorzec odpowiedzi nie jest wysyłany w publicznej liście zadań.

Odpowiedzi obliczane przez lekcję kątów są sprawdzane przez jej solver. Jawny wzorzec liczbowy jest porównywany dokładnie, w tym ułamek z liczbą dziesiętną. Otwarte wypowiedzi bez wzorca oraz odmienne zapisy wymagające interpretacji pozostają do oceny nauczyciela. Bank ćwiczeń nie uruchamia sam treningu wag.

## Wyniki sprawdzianów

| Zakres | Wynik |
|---|---:|
| Obliczenia kątów, nieprawidłowe dane, role i bank nauczyciela | 36/36 |
| Działająca aplikacja: strony, rozmowa, lekcje, hasło, macierze i fizyka | 20/20 |
| Wspólny interfejs kontekstu — narzędzia i wybrany wymiar | 12/12 |
| Działający asystent — rozmowa, uzupełnienie danych, figury, całki, macierze, fizyka i ochrona hasłem | 12/12 |

W przeglądarce potwierdzono też pojawienie się fizyki po wybraniu liceum, przełączenie etapu po wybraniu trójkąta, widoczność okienka i odpowiedź dotyczącą wskazanego α=40°. Testy używały danych przykładowych; nie edytowano rachunków ani prywatnego banku użytkownika.

## Zakres wdrożenia

Zmiany są w instalacji roboczej. Wagi TSI nie zostały zmienione ani ponownie wytrenowane w ramach tego etapu. Swobodna rozmowa nie osiągnęła wymaganego poziomu. Opcjonalne zewnętrzne AI przez API pozostaje do podłączenia; obecnie nie wysyłamy tych zadań do zewnętrznego modelu. ZIP i osobne katalogi portable nie zostały w tym etapie przebudowane.

![Strona powitalna](welcome-secondary.png)

![Wirtualny asystent z wybranym kątem](virtual-assistant-triangle.png)
'''
(D/'docs/WIRTUALNY_ASYSTENT_I_NAUCZYCIEL_2026-10-24.md').write_text(report,encoding='utf-8')
readme='''# TSI-math-validator-5

**Stan: 24 października 2026.** Lokalny warsztat matematyki: obliczenia, rysunki, sprawdzanie rozwiązań i nauka z wirtualnym asystentem TSI.

## Co działa

| Dział | Możliwości |
|---|---|
| Start | Menu „co, gdzie i jak”; poziom podstawowy, licealny i akademicki |
| Wirtualny asystent | Wyskakujące okienko **Zapytaj TSI**; pomocnik, nauczyciel, narrator; kontekst bieżącego zadania i klikniętej wielkości |
| Figury i bryły | 19 modeli, podstawy nazw i części, obwody, pola, powierzchnie, objętości, jednostki i rysunki |
| Trójkąty i kąty | Trzeci kąt, trójkąt równoramienny, równoboczny i prostokątny, kąty zewnętrzne, cosinusy i wektory; wskazówki oraz własne odpowiedzi |
| Równania i funkcje | Rozwiązania, dziedzina, pochodne, zera, ekstrema, asymptoty i wykresy w obsługiwanym zakresie |
| Całki | Oznaczone i nieoznaczone, wykresy, pierwotna, kontrola pochodną, dziedzina, osobliwości, pole ze znakiem i geometryczne; π, e, `^` i `**` |
| Zadania tekstowe | Dane, niewiadome, zależności i rysunki dla rozpoznanych konstrukcji; lekcje kątów także na stronie zadań |
| Fizyka | Dział dostępny z każdego panelu; w menu poziomów od liceum, z wprowadzeniem do wielkości i jednostek; cztery modele mechaniki pręta |
| Pozostałe narzędzia | Macierze, logika klasyczna i T/F/U, audyt kroków, korekta wzorów z dokumentów i obrazów, mini klawiatura matematyczna |
| Nauczyciel | Bank zadań według działu i poziomu: dodawanie, edycja, wycofanie i przywracanie; razem z poprawkami i uczeniem TSI, **pod hasłem** |
| Nauka ucznia | Wspólna oprawa **Nauka · Ocena · Powtórki**, lokalna historia prób, pogrubione odpowiedzi i przekreślenie potwierdzonych błędów |

Przy zmianie figury etap nauki dopasowuje się do jej tematu. Kliknięcie wymiaru zawęża pomoc do tej wielkości; „Całe zadanie” przywraca pełny zakres. Zmiana danych unieważnia wcześniejsze obliczenie w kontekście asystenta.

## Jak zacząć

Uruchom lokalny panel i otwórz **`http://127.0.0.1:8795/start`**. Wybierz dział, poziom i tryb Obliczenia / Wiadomości / Nauka. Przyciskiem **Zapytaj TSI** otworzysz asystenta. **Nauczyciel** prowadzi do chronionej konsoli; używa dotychczasowego hasła panelu poprawek.

| Przykład | Wynik lub działanie |
|---|---|
| `Policz kąt trójkąta` | TSI pyta o dane |
| Następnie `40 i 60` | Trzeci kąt: **80°** |
| Prostokąt, boki 4 cm i 3 cm | Pole: **12 cm²** |
| `x^2 - 64 = 0` | **−8 i 8** |
| Całka z `x^2` od 0 do 3 | **9** |
| Kliknięcie α=40° i „Wyjaśnij” | Pomoc dotycząca wybranego kąta |

## Sprawdzenia i stan TSI

Lekcje i bank nauczyciela: **36/36** kontroli. Integracja działającej aplikacji: **20/20**. Działający wirtualny asystent i jego kontekst: **12/12**. [Dokładny zakres](docs/WIRTUALNY_ASYSTENT_I_NAUCZYCIEL_2026-10-24.md).

Wagi działającego TSI zachowano. Ostatni udokumentowany moduł dowodowy: **10 227 859 parametrów**, **41,28 MB** pliku wag — to jeden składnik aplikacji, nie całe portable. Swobodna rozmowa nie osiągnęła wymaganego poziomu. Dostęp do zewnętrznego AI przez API nie jest jeszcze podłączony.

Nowe funkcje działają w katalogu roboczym. **ZIP i osobne portable nie zostały w tym etapie uaktualnione.** Wcześniejsza paczka Windows x64 zawiera własny Python, biblioteki, kod i aktywne modele; uruchamia się przez `START.bat`.

## Podgląd

![Start — poziom licealny](docs/welcome-secondary.png)

![Wirtualny asystent — pomoc do wybranego kąta](docs/virtual-assistant-triangle.png)

[Przebieg prac i ograniczenia zakresu](docs/WIRTUALNY_ASYSTENT_I_NAUCZYCIEL_2026-10-24.md) · [README sprzed przebudowy](docs/archiwum/README_before_virtual_assistant_2026-10-24.md) · [Wcześniejsza integracja pamięci](docs/PAMIEC_TSI_2026-10-24.md)
'''
(D/'README.md').write_text(readme,encoding='utf-8')
for name in ['README.md','docs/WIRTUALNY_ASYSTENT_I_NAUCZYCIEL_2026-10-24.md']:
 value=(D/name).read_text(encoding='utf-8');assert 'C:/Users/' not in value and 'C:\\Users\\' not in value
(W/'course-assistant-20261024/publication-files.json').write_text(json.dumps(['README.md','docs/WIRTUALNY_ASYSTENT_I_NAUCZYCIEL_2026-10-24.md','docs/archiwum/README_before_virtual_assistant_2026-10-24.md','docs/virtual-assistant-triangle.png','docs/welcome-secondary.png'],indent=2),encoding='utf-8')
print('README, raport i podglądy przygotowane; tylko dokumentacja, bez prywatnych ścieżek.')
