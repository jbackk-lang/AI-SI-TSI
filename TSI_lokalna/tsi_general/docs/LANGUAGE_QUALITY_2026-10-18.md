# Sprawność językowa TSI — 2026-10-18

Przegląd rzeczywistych odpowiedzi: 20 wypowiedzi w 7 oddzielnych sesjach. Nowa izolowana pamięć testowa; bez uczenia i zmian danych użytkownika. Pełny zapis: LANGUAGE_QUALITY_2026-10-18.json.

## Wynik

8 wypowiedzi obsłużono adekwatnie do polecenia (wliczając potrzebne pytanie o kwotę zapłaty oraz odczyt notatki pokazanej w dodatkowych rekordach). 10 wypowiedzi zakończyło się ogólnym pytaniem o rodzaj zadania mimo czytelnej intencji lub kontekstu. Dwie odpowiedzi relacyjne zachowały odmienny status, ale pokazały angielskie etykiety i jednakową strzałkę także przy negacji. To przegląd jakościowy małej próbki, nie miara ogólnej skuteczności ani niezależny benchmark.

## Konkretne obserwacje

- „Odejmij 7 od 20.” → „13”. „Czy możesz odjąć 7 od 20?” → ogólne pytanie o rodzaj zadania.
- Zapis liczebników słownie w nowej konstrukcji zdania nie został obsłużony; ten test nie rozdziela wpływu liczebników od składni.
- „Kupiono 3 produkty po 12 zł. Ile reszty?” → trafne pytanie o kwotę zapłaty. „Zapłaciłem 50 zł.” → brak kontynuacji, choć można już obliczyć 14 zł reszty.
- Jawne zapisanie i wyszukanie notatki działa. „Kiedy mam termin?” nie odczytuje tej samej notatki.
- „pochodna x^2” → „2*x”. Prośba o wyjaśnienie i następnie całkę „tej funkcji” nie korzystają z kontekstu.
- Koniunkcja i alternatywa faktów dały odpowiednio „fałsz” i „prawda”; pytanie „Dlaczego?” nie uzyskało uzasadnienia.
- Relacje dodatnia i przecząca pokazują odpowiednio „assertion” i „negative”, lecz identyczne „Alice -> Bob”. Dla odbiorcy negacja jest niedostatecznie czytelna.
- Powitanie działa. „Co umiesz?” oraz prośba o krótkie podziękowanie nie są obsługiwane.

## Wniosek i priorytety

Poprawność ograniczonych obliczeń nie oznacza swobodnej sprawności językowej. Największe braki: parafrazy, uzupełnianie brakujących danych w rozmowie, odwołania do poprzednich odpowiedzi, wyjaśnienia oraz naturalne wyszukiwanie pamięci. Samo zwiększenie modelu nie zostało w tym badaniu sprawdzone; nie można uznać go za potwierdzone rozwiązanie tych problemów.

Przy kolejnych zmianach oceniać pełną odpowiedź, znaczenie negacji, użyteczność doprecyzowania i zakończenie rozmowy — poza wynikiem i statusem. Zachować tę próbkę jako regresję; uogólnienie sprawdzać na nowych wypowiedziach, których nie używano do uczenia.
