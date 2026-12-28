# TSI — wspólny kontekst i kontrola odpowiedzi, 2026-10-19

## Działanie

- Odczyt celu, niepewność roli i brak danych są zapisywane oddzielnie. Niepewna rola nie usuwa rozpoznanej prośby o pracę ze źródłem.
- Tekst rozmowy, dokumenty, wklejony materiał, nowe notatki oraz odczytane źródła internetowe korzystają ze wspólnego rejestru kontekstu. Wyniki narzędzi pozostają osobną kategorią danych pochodnych.
- Źródła mają identyfikator, wersję, skrót i pochodzenie. Zastąpienie tekstu zachowuje poprzednią wersję potrzebną do audytu. Reset usuwa aktywny kontekst; nie kasuje trwałych notatek ani historii wersji.
- Wczytany materiał nie blokuje potwierdzonych obliczeń, jawnie wybranego działu ani pytania o bieżący czas. Pytanie o źródło może po rachunku wrócić do materiału.
- Przycisk „Sprawdź odpowiedź” kontroluje poprzednią odpowiedź. Dla obsługiwanych rachunków ponawia obliczenie; dla cytatu sprawdza zgodność z zapisaną wersją źródła. Kolejny audyt nadal dotyczy pierwotnej odpowiedzi.
- Gdy czytnik odnajduje tylko związane fragmenty, pokazuje je jako częściowe dowody, bez deklarowania rozwiązania całego pytania.

## Granice

Nie jest to ogólna samokontrola znaczenia dowolnej wypowiedzi. Potwierdzenie rachunku nie potwierdza automatycznie interpretacji całego polecenia. Dosłowne dopasowanie cytatu nie dowodzi pełnej odpowiedzi na pytanie. Brak wystarczającej kontroli daje wynik nierozstrzygnięty.

Dwie próby treningu dodatkowego detektora naturalnych próśb o audyt nie spełniły warunków aktywacji. Detektor nie jest wdrożony. Kontrola jest dostępna przez przycisk oraz jawny tryb API audit. Nie zmieniono wag głównego rdzenia ani chronionego czytnika poleceń.

## Weryfikacja

Raporty lokalne: workflow-report.json, api-report.json oraz raport wcześniejszych 25 testów regresji. Próby treningowe i ich nieudane wyniki pozostają zachowane oddzielnie.
