# Panel TSI — PL/EN i większa rozmowa, 18 października 2026

Dodano przełącznik języka interfejsu PL/EN w nagłówku. Tłumaczy menu, przyciski, etykiety, pomoc i stan aplikacji. Wybór zostaje zapisany w przeglądarce. Przełącznik nie tłumaczy automatycznie treści rozmów ani wpisanych poleceń; język odpowiedzi zależy od obsługi konkretnego zadania.

Okno rozmowy ma domyślnie 18 rem wysokości, około 10–11 wierszy tekstu. Można je dodatkowo rozciągać pionowo; dłuższa rozmowa przewija się wewnątrz okna. Polecenie pozostaje pod rozmową, a dane i szczegóły pod odpowiedziami. Nie zmieniono historii ani rdzenia modelu.


## Język odpowiedzi — uzupełnienie

Panel przekazuje teraz wybrany język odpowiedzi do backendu. Objaśnienia stanów T/F/U, powitanie, pomoc, możliwości i obsługiwane komunikaty dialogowe uwzględniają ten wybór. Zmiana działa też w środku rozmowy; treść źródła, wartości liczbowe i cytaty zachowują oryginał. Zapis historii zawiera tę samą odpowiedź, którą pokazuje panel. Wywołania API bez preferencji zachowują poprzednie działanie.

Nie jest to translator dowolnych tekstów: skrót i redakcja podanej treści zachowują jej język. Gdy brak angielskiej realizacji odpowiedzi, aplikacja informuje o tym po angielsku i zachowuje oryginalny wynik w szczegółach. Nie oznacza to poszerzenia rozumienia dowolnych pytań ani nowego treningu modelu. Testy tego kontraktu: 13/13.
