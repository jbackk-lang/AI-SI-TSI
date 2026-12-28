# KHIPU-NEURAL — adaptacja do TSI, 18 października 2026

## Stan

Do lokalnego TSI dodano `modules/tsi_khipu.py`: PyTorch zamiast ręcznego forward/backward w NumPy. Zachowano autorstwo, licencję i identyfikator źródła `ae2bb87f5d954c3c22e3ce414b8d74938c604b9c`. Kod obliczeń modułu nie importuje NumPy. Globalna biblioteka nie była zmieniana.

Moduł zawiera ciągły lub kwantyzowany bottleneck oraz agregację sąsiednich par. Jest dostępny do dalszej pracy, ale nie został ustawiony jako aktywny filtr rozmowy ani zamiennik rdzenia. Wagi referencyjne pochodzą z syntetycznego zadania kategorii; nie należy używać ich jako klasyfikatora prawdy lub przyczynowości.

## Sprawdzenie

- 16/16 testów: zgodność z NumPy dla forward i gradientów STE na pięciu ziarnach, remisy, zera, różne szerokości, brakujące dane, NaN/Inf, wszystkie 512 wejść State9.
- Stan9 daje 252 dopuszczalne kody. To kompresja stratna; kod nie jest identyfikatorem faktu ani dowodem równoważności znaczenia.
- Własny benchmark: pięć ziaren, 400 kroków treningu, odłożona walidacja i test; cztery zaszumione kategorie. Średni test MAE: zwykła sieć **0,34357**, ciągły bottleneck **0,18822**, kwantyzacja **0,20669**. Przy większym szumie: odpowiednio **0,76290**, **0,62938**, **0,69260**. Nie potwierdzono przewagi twardej kwantyzacji nad ciągłą kompresją.
- Na istniejącym zbiorze cech porównywania ról TSI: pięć ponownych treningów, za każdym razem **1200/1200**, zero fałszywych T — dla obecnej architektury oraz obu wariantów bottlenecku. Obecny porównywacz ma 259 parametrów, nowe głowice 464. Brak wykazanej poprawy uzasadniającej wymianę.
- To sprawdzenie cech porównywacza oraz kategorii syntetycznych; nie walidacja dowolnej polszczyzny ani wnioskowania przyczynowego.

## Zastosowanie w dalszym rozwoju

Najbardziej uzasadniona ścieżka to ciągły bottleneck jako dodatkowa reprezentacja kategorii. Filtr ról/faktów wymaga etykiet właściwych ról, zachowania negacji i masek braków oraz niezależnego audytu. Przyczyna musi mieć jawne dane lub regułę; podobieństwo skompresowanych kodów nie dowodzi przyczynowości. Liczby, jednostki, cytaty i precyzyjne wartości zachowują pełną reprezentację poza kompresją.

Wprowadzono maskowanie nieobecnych elementów przy agregacji; brak nie staje się potwierdzeniem kategorii. Gradient STE ma jawnie zdefiniowaną pochodną zastępczą, nie jest prawdziwą pochodną funkcji schodkowej. PyTorch usuwa konieczność ręcznego propagowania gradientów, nie dowodzi poprawności każdej przyszłej architektury.

## NumPy

Użyta wersja: 2.5.3. W porównanych obliczeniach nie odtworzono zgłoszonej z pamięci usterki przeliczania. Bez konkretnego wejścia i oczekiwanego wyniku nie można wskazać ani ogłosić naprawy błędu biblioteki. Oryginalny projekt opisuje osobno wcześniej poprawiony błąd własnego gradientu — nie utożsamiamy go z błędem NumPy.

## Odtwarzalność

Skrypty, raporty, wszystkie referencyjne checkpointy i manifest: `training/khipu-port-2026-10-18`. Aktywny rdzeń, pamięć użytkownika i dotychczasowy filtr nie zostały zmienione. Nie uruchomiono uczenia w tle. Dalsza promocja wymaga poprawy na odłożonych zadaniach TSI i zachowania wcześniejszych wyników.
