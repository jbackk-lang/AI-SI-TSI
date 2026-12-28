# Pierwszy trening korekty błędów

**Uwaga po audycie:** w trzech przykładach parser pominął źródło wewnątrz
wypowiedzi użytkownika. Etykiety wskazywały wtedy nieobecne źródło i
zaburzały trening. Ta próba nie jest miarodajnym testem uczenia korekty
na poprawnie oznaczonych danych. Poprawiony przebieg: dual-error-practice-v3.

Wykonano 80 kroków uczenia drugiej połowy na 16 rzeczywistych błędach
pierwszej, z domieszką dawnych zadań. Pierwsza połowa i router były
zamrożone. Trenowano 4 218 917 parametrów, w tym pamięć H512.

Strata walidacyjna korekty wzrosła z 0,714664 do 1,459233. Strata na
dawnych zadaniach spadła z 1,668714 do 0,751840. Te dwa wskaźniki
nie oznaczają poprawy pełnych odpowiedzi.

Zgodnie z pierwotnym kryterium wyboru żaden krok nie poprawił straty
walidacyjnej. Zapisany candidate.pt ma więc krok 0, czyli stan początkowy.
Wyniki generacji w report.json dotyczą tego wybranego stanu, a nie wag
po 80 krokach: nowe zadania 0/8, stare zadania 5/7, bez zmiany względem
punktu wyjścia. Nie należy przedstawiać ich jako oceny końcowych wag
treningowych. Tej wersji skryptu zabrakło zapisu ostatniego stanu.

Na prośbę o dalszą analizę błędów przygotowano osobną próbę
dual-error-practice-v2: mniejszy krok uczenia, zapis wag i optymalizatora
co 10 kroków, ocena stanu końcowego nawet przy gorszej walidacji.
Próba v2 startuje ponownie z pierwotnego modelu, nie wznawia
niezapisanych aktualizacji z tej próby.

Próba kontrolna ma 8 osobnych zadań z błędnymi szkicami; nie użyto ich
do gradientów ani wyboru modelu. Próba walidacyjna ma 6 błędnych i 2
poprawne szkice, mimo wspólnego polecenia nazwania szkicu błędnym — jest
to ograniczenie konstrukcji walidacji. Wszystkie 16 szkiców treningowych
było rzeczywiście błędnych. Dane i odpowiedzi pozostają w dataset.json.

Nic nie wdrożono do działającego panelu.
