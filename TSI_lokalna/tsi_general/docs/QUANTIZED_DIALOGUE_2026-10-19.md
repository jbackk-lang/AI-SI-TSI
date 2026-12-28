# Pamięć dialogu KHIPU — stan 2026-10-19

Włączona lokalnie: kodowanie 65 osi, 9 bajtów kodu na wypowiedź. Pełne teksty i role pozostają zachowane; cała pamięć zajmuje więcej niż same kody. Bufor obejmuje 64 wypowiedzi na sesję. Nowa rozmowa oddziela pamięć; polecenie nowego tematu zeruje bufor.

Kody służą do wyszukania wcześniejszej pary wypowiedzi, jeśli bieżąca interpretacja zawiedzie. Odnaleziony kontekst ponownie sprawdza uczony selektor narzędzi. Kody nie stanowią dowodu poprawności ani nowej wiedzy. To kodowanie podczas używania, a nie trening wag podczas rozmowy.

Uczony selektor dialogowy korzysta z trzech ciągłych modeli KHIPU-65 i wcześniejszego enkodera; kwantowana pamięć korzysta z osobnego wytrenowanego KHIPU-65. Odpowiedzi pojęciowe i rady pisarskie pochodzą z jawnych lokalnych zasobów. Generator swobodnych wypowiedzi nie został uruchomiony.

Sprawdzenie: 25 testów integracyjnych, 6 kontroli pamięci. W pięciu wymianach kodowanie i zapis zajmowały 31–52 ms, bez czasu pierwszego załadowania modeli i bez czasu obliczania odpowiedzi. Nie wykazano jeszcze poprawy jakości dzięki odzyskiwaniu kontekstu.

Kontrola działającego panelu: cztery kolejne wiadomości — możliwości, definicja programowania, suma 8+7 i godzina — zakończone odpowiedziami i kodowaniem (28–67 ms na parę). Nowa rozmowa zaczyna osobny bufor.

Osobna próba uczenia ze słownika Pythona przez KHIPU-129: 12 epok, żadna nie zachowała wyniku 39/56 wcześniejszych zadań przy poprawie nowych. Maksymalnie 9/32 nowych odpowiedzi, ale 33/56 wcześniejszych. Nie wdrożono; wybrany checkpoint epoki 0 nie jest wytrenowanym ulepszeniem.
