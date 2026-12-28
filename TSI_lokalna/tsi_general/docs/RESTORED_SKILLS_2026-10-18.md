# Przywrócone umiejętności i trening — 18.10.2026

## Wynik użytkowy

Przywrócono polecenia kalkulatora naukowego PL/EN, pochodne, całki, logarytmy, silnię, kombinacje, upraszczanie i rozwiązywanie równań. Działają polskie działania na liczbach oraz plany dwuetapowe. Użytkownik otrzymuje nazwę brakującej wartości, np. kwotę zapłaty. Negacja, alternatywa i niezgodność operacji zatrzymują wykonanie.

Przywrócono też 10 sprawdzonych przykładów programistycznych oraz zapis relacji między nazwami. Relacja najpierw jest propozycją; dopiero jawne potwierdzenie ze źródłem pozwala jej użyć. Sprzeczność nie nadpisuje wcześniejszych relacji.

## Nowy uczony moduł

Wytrenowano od zera dodatkowy klasyfikator umiejętności: **263 508 parametrów**, cechy słów, par słów i trójek znaków, MLP o szerokości 64. Dwa przebiegi po 500 kroków; drugi poszerzył materiał o zwykłe polecenia bez zwrotów grzecznościowych. Model wybierano według odrębnego zestawu deweloperskiego. Pierwszy model i raport zachowano w kopii do cofnięcia.

Aktywny drugi wariant: **901 przykładów treningowych**, 84 deweloperskie i 84 w odłożonej ocenie. Wynik klasyfikatora: **82/84**; obejmuje 74 nowe sformułowania i 10 ponowionych ocen katalogu kodu. Dwa błędy dotyczyły obcych tematów rozpoznanych jako przykład kodu. Kontroler aplikacji dodatkowo wymaga zgodności z zakresem zadania i nie traktuje samej pewności modelu jako zgody na wykonanie.

Liczby są maskowane przy klasyfikacji. Model wybiera typ operacji; nie uczył się w tym treningu rachunku. Nie użyto pamięci użytkownika ani dosłownych wejść z wcześniejszej próbki regresyjnej. Warianty znanych typów zadań nie stanowią dowodu ogólnego rozumienia języka. Szczegółowy zbiór, krzywa treningu i wszystkie wyniki są w `artifacts/skills`.

## Kontroler znaczenia

Czytnik proponuje umiejętność. Ograniczony solver językowy sprawdza pełne dopasowanie polecenia, role argumentów, kolejność działań, zachowanie liczb, zgodność propozycji z kontraktem oraz niezerowy dzielnik. Dopiero zgodny plan trafia do kalkulatora. Nierozpoznany fragment nie jest pomijany.

To solver dla opisanych rodzin poleceń, nie dla dowolnej wypowiedzi. Matryce budowy zdań, części mowy i odmiany pozostają współdzielone z warsztatem matematycznym. Rdzeń **H512 i jego wagi nie zostały zmienione**; trening dotyczy nowego modułu umiejętności. Model wybiera także gotowy przykład kodu — nie jest to trening swobodnego generowania programów. Program nie uruchamia proponowanego kodu.

## Weryfikacja

- 58 testów zachowania wcześniejszych funkcji i nowych wariantów: przeszły.
- 4 dodatkowe próby obcych tematów oraz poleceń potwierdzania relacji: przeszły.
- Znana próbka starych zadań: **18/43 → 42/43**, braków obsługi **23 → 0**. Dawne polecenia naukowe **0/12 → 12/12**, warianty w dziale obliczeń **4/8 → 8/8**, polskie polecenia i plany dwustopniowe **0/5 → 5/5**.
- Pozostała różnica jest limitem: `2**3**2` daje prawidłowe `512`, zamiast dawnej odmowy małego narzędzia. Zachowano to rozszerzenie.
- Oryginalne testy plików i źródeł: 9 przeszło, 1 pominięty z powodu braku uprawnień do dowiązania symbolicznego.

Ponowiona stara próbka służy regresji, nie niezależnej ocenie generalizacji. Brakujących plików wejściowych dawnych testów dokumentów i dat nadal nie zaliczono. Próby wykonano w oddzielnej pamięci. Archiwum AI-SI i prywatna pamięć użytkownika nie były materiałem treningowym.

## Obsługa

W istniejącym panelu wpisz np. `pochodna sin(x)`, `całka x^2 od 0 do 2`, `Odejmij 85 od 17.` albo `Add 2 to 5, then multiply by 9.`.

Relacje: `Alice links to Bob.`, następnie `Potwierdź relację: materiał użytkownika`, potem `Idź od Alice przez 1 relacje`.

Kopia do cofnięcia zmian jest w `backups/before-skills-restoration-2026-10-18`; pierwszy uczony wariant — w `backups/skills-round1`. Źródłowy dawny program pozostaje w archiwum.
