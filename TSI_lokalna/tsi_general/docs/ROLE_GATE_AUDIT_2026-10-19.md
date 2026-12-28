# Audyt blokowania intencji przez niepełne role — 2026-10-19

Stwierdzono kolizję: czytnik odrzucał całą intencję source_question, jeśli pewność dodatkowej roli była niższa niż 0,90. Pewność celu mogła jednocześnie przekraczać 0,99. Nie blokowało to treningu wag; zatrzymywało wykorzystanie wyniku w aplikacji.

Porównano te same wagi i teksty po zmianie wyłącznie tego warunku: zestaw doboru — 144 → 189 zatwierdzonych celów, wszystkie poprawne; zestaw kontrolny — 184 → 237, wszystkie poprawne. Przybyło 45 + 53 poprawnych intencji. Są to wcześniej używane zestawy rozwojowe, nie nowy niezależny audyt. Nie jest to przyrost umiejętności wag ani dowód ogólnej bezbłędności.

Wdrożona zmiana: cel pozostaje dostępny przy nieustalonej roli; TSI prosi o materiał zamiast odrzucać rozpoznaną prośbę. Rola o zbyt małej pewności nie otrzymuje potwierdzenia. Nie zmieniono wag ani kontraktów wykonania obliczeń.

Próba całej aplikacji: polecenia Podaj termin wydarzenia: spotkanie oraz Podaj osobę prowadzącą: szkolenie wcześniej otrzymywały ogólne nieobsługiwane polecenie, po zmianie wskazują brak źródła. Pytanie o planowaną datę nadal trafia do kontroli czasu, a prośba o samowalidację pozostaje nieobsługiwana; usunięcie tego warunku nie naprawia wszystkich ograniczeń.

Pozostałe kontrolowane ograniczenia: limit 48 tokenów chroni przed użyciem modelu poza jego oknem wejścia; potwierdzanie roli macierzą pytań ogranicza szczegółowość metadanych, ale nie odrzuca całej intencji; kontrola ról liczb w narzędziach jest oddzielna. Testy wcześniejszych zachowań: 25/25.
