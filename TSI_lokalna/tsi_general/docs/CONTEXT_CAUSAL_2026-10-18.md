# Macierz kontekstowo-przyczynowa — 18 października 2026

## Korzystanie w tej samej rozmowie

```text
Macierz przyczynowa: Fakt: pada deszcz. Jeśli pada deszcz, to ulica jest mokra. Deszcz powoduje wzrost poziomu wody.
```

Dostępne są też „Macierz kontekstowo-przyczynowa:” i „Pokaż macierz przyczynową” dla tekstu wcześniej podanego przez „Przeczytaj:”. Nowy przykład dodano do pomocy; obecnie jest 28 przykładów. Nie dodano nowej strony panelu.

Macierz przechowuje osobno przyczyny, reguły warunkowe, kolejność w czasie oraz wnioski zapisane w źródle. Każde pole ma stan T, F albo U oraz trójelementowy wektor. Nieopisane połączenie ma U. Źródłowe cytaty i sprzeczności pozostają zachowane.

## Rozpoznawane konstrukcje

- „A powoduje B”, „A jest przyczyną B” — przyczyna podana w źródle.
- „A nie powoduje B” — jawne zaprzeczenie tej relacji.
- „Ponieważ A, B”, „B, ponieważ A”, „B, bo A”, „A, dlatego B”, „B dlatego, że A” — kierunek przyczyna–skutek z zachowaniem kolejności logicznej.
- „Jeśli A, to B” lub „Jeżeli A, B” — osobna reguła warunkowa, nie automatycznie przyczyna.
- „Najpierw A, potem B”, „A poprzedza B” — kolejność bez dopisywania przyczyny.
- „A, więc B” i „A, zatem B” — osobna warstwa wniosków zapisanych w tekście.
- „Fakt: A”, „Nieprawda: A”, „Nieznane: A” — jawnie podany stan zdania. Zwykłe zdanie staje się faktem tylko w zakresie potwierdzonym przez dotychczasowy kontroler; pozostałe atomy pozostają U.
- „W piątek: …”, „W sobotę: …”, „W biurze: …” — jawnie wydzielone konteksty. Różne konteksty nie są uśredniane ani automatycznie utożsamiane.

Treści A i B są literalnymi zdaniami lub nazwami zdarzeń; nie jest to lista gotowych pełnych zadań. Tożsamość atomów opiera się na tym samym zapisie z pominięciem wielkości liter i zbędnych odstępów. Nie usuwa się polskich znaków. Parafrazy, zaimki i tożsamość zdarzeń nie są tu jeszcze rozwiązywane automatycznie.

## Wnioskowanie i bezpieczeństwo znaczenia

Jeżeli źródło podaje fakt A oraz jawną regułę „Jeśli A, to B”, aktywny uczony moduł logiki TSI łączy wektory antecedentu i reguły przez AND; potwierdzone uruchomienie pozwala wyprowadzić B w granicach tych założeń. Ślad pokazuje aktywacje T/F/U oraz cytowaną regułę.

Fałszywe A nie oznacza fałszywego B. Nieznane A nie potwierdza B. Sama relacja „A powoduje B” nie jest używana jako reguła wystarczająca do B — przyczynę odróżniamy od wystarczającego warunku. Nie dopisujemy bezpośredniej przyczyny A→C tylko z A→B i B→C.

Sprzeczne fakty lub wersje tej samej zależności w tym samym kontekście otrzymują U i zachowują obie wersje. Sprzeczny wniosek nie uruchamia kolejnych reguł. Pytanie nie jest twierdzeniem. „Prawdopodobnie”, „być może” i podobne zastrzeżenia pozostawiają zależność U. Niezgodne nawiasy lub niejednoznaczne zagnieżdżenie zatrzymują potwierdzanie całości.

Macierz opisuje informacje zadeklarowane w źródle, nie dowodzi prawdziwości przyczyn w świecie. Wyprowadzenie zdania o poleceniu nie wykonuje tego polecenia: węzły pozostają danymi.

## Sprawdzenie i zakres

Końcowe testy tej macierzy: **38/38**, 58,01 s. Obejmują kierunki relacji, oddzielne warstwy, brak przyczynowości przy współwystępowaniu, konflikty, konteksty, polskie znaki, niepewność, pytania, nawiasy, limity, natywne wnioskowanie, brak odwracania implikacji, zatrzymanie po sprzeczności i izolację sesji. Wcześniejszy przebieg obejmował 68 testów nowego przepływu oraz wybranych dawnych rozmów, matryc, pełnych odpowiedzi i wektorowego wiązania ról; wszystkie przeszły. Dodatkowo ponowiono trzy testy aktywacji natywnej logiki po poszerzeniu śladu.

W przeglądarce sprawdzono siedem poleceń: nową macierz, brak fałszywej przyczyny, rozdzielenie kontekstów, zablokowanie następstw sprzecznego faktu oraz zachowanie poprzedniego łączenia wektorów i pełnych odpowiedzi. Bez błędów JavaScript i poziomego przepełnienia przy 375 px. Ostatnia pełna regresja przed tą macierzą wynosiła 200/200; nowej wersji nie przypisujemy nieuruchomionego pełnego przebiegu.

Limit to 40 krótkich zdań i 24 węzły; przekroczenia wymagają podziału tekstu, nie obcinania warunków. Obecnie obsługiwane są opisane polskie łączniki i jawne konteksty. Pełne drzewa zdań złożonych oraz angielski czytnik nie zostały jeszcze wdrożone. Docelowo osobne reguły PL/EN mają zasilać tę samą strukturę znaczenia; translator może być pomocą z zachowaniem oryginału.

## Pojemność przy zapominaniu

Zapisano `data/training_capacity_policy.json`. Powtarzalna utrata wcześniej poprawnych przypadków ma uruchamiać kontrolę pojemności odpowiedniego modułu, powiększenie i trening z powtórkami. Dla natywnego H512 zachowano kandydatów szerokości 640, 768 i 1024; wybór wymaga pomiaru. Dla modułów pomocniczych zwiększa się ich własną szerokość, jeśli regresja dotyczy tych modułów. Starsze wagi są zachowywane. Wdrożenie dopiero po potwierdzeniu poprawy i utrzymania wcześniejszych umiejętności. Polityka dotyczy kolejnych jawnie zlecanych treningów; nie włącza samoczynnej wymiany wag podczas rozmowy.

W tym etapie wykorzystano istniejącą logikę; nie trenowano nowych wag ani nie użyto prywatnych rozmów jako materiału. Kopia do cofnięcia: `backups/before-context-causal-2026-10-18`. Wyniki i demonstracja: `docs/context-causal-2026-10-18`.

![Macierz przyczyn i warunków — dane demonstracyjne](dashboard-context-causal.png)
