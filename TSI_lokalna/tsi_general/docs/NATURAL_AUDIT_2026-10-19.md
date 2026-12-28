# TSI — trening audytu wypowiedzi, 2026-10-19

Włączono własny uczony detektor próśb o sprawdzenie poprzedniej odpowiedzi, PL/EN. Ma 145 890 parametrów. Trening uzupełniający: 2859 przykładów, 20 epok, z odtwarzaniem wcześniejszych przykładów. Nie zmieniono wag głównego rdzenia TSI ani chronionego czytnika poleceń.

## Wyniki i kryterium

Łagodniejsze kryterium wdrożenia dla wyboru czynności: precyzja co najmniej 90% i rozpoznanie co najmniej 75% próśb w oddzielnym teście. Nie obniżono kryteriów potwierdzenia poprawności rachunku ani zgodności ze źródłem.

- Walidacja: 86/86 próśb rozpoznanych, 0 błędnych uruchomień na pozostałych 263 przykładach.
- Nowy test: 13/16 próśb rozpoznanych, 0 błędnych uruchomień na 24 innych poleceniach. Jedna z trzech pominiętych próśb trafia do doprecyzowania; dwie pozostają nierozpoznane.
- Poprzedni test: 16/16 próśb zachowanych, 0 błędnych uruchomień na 24 innych poleceniach. Jest to kontrola zachowania wcześniejszych umiejętności, nie nowy niezależny test.

To ograniczone zestawy syntetyczne i ręcznie opracowane, nie dowód ogólnego rozumienia języka. Pierwsza integracja błędnie przechwytywała niektóre znane polecenia mimo dobrego wyniku tego zestawu. Poprawiono kolejność: działające narzędzia i rozpoznane działania mają pierwszeństwo, a audyt obsługuje pozostałe pasujące prośby. Zapis rozpoznania zachowuje informację o odrzuconej propozycji detektora.

## Działanie

Naturalna prośba, np. „Sprawdź swoją poprzednią odpowiedź”, może uruchomić kontrolę bez naciskania przycisku. Niższa pewność daje doprecyzowanie z możliwością użycia istniejącego przycisku. Doprecyzowanie i kolejne audyty nie zastępują pierwotnej odpowiedzi jako celu kontroli.

Dla obsługiwanych rachunków TSI ponawia obliczenie i w razie różnicy wskazuje poprawiony wynik, zachowując oryginalny zapis. Awaria narzędzia albo brak wystarczającej kontroli daje wynik nierozstrzygnięty. Kontrola cytatu potwierdza obecność fragmentu w wersjonowanym źródle, bez deklarowania pełnej poprawności interpretacji.

## Sprawdzenie integracji

31 kontroli dialogu (PL/EN, powtarzanie audytu, korekta, brak poprzedniej odpowiedzi, doprecyzowanie), 25 wcześniejszych regresji i oddzielne kontrole API. Raporty oraz wszystkie próby treningowe zapisano lokalnie.
