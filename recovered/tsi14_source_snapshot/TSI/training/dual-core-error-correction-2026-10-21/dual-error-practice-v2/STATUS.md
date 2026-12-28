# Próba przerwana: błąd strukturalnego odczytu źródeł

Przerwano po zapisanym kroku 20. Trzy z 16 przykładów treningowych miały
źródła wewnątrz wypowiedzi użytkownika, np. „Użytkownik: Przeczytaj źródło
[S1]: …”. Zbyt wąski parser nie nadawał im identyfikatorów źródła, mimo
etykiety wskazującej S1 lub S2. Kara za wybór nieobecnego źródła dominowała
stratę części minibatchy. Zapisane wagi nie nadają się do wdrożenia.

Problem dotyczył również pakowania danych pierwszej próby korekty.
Wyników tamtych treningów nie należy interpretować jako miarodajnej oceny
zdolności sieci do uczenia korekty na poprawnie oznaczonych źródłach.

Wprowadzono wspólny parser source_spans.py dla nowego SDK i pakowania
treningowego. Rozpoznaje jawne deklaracje źródeł w wypowiedziach, ignoruje
cytowane szkice zaczynające się od > i zwykłe cytowania kończące odpowiedź.
Dodano przerwanie pakowania przy etykiecie źródła nieobecnego w wejściu.
Powtórzenie od pierwotnych wag: dual-error-practice-v3, z nowym pomiarem
punktu wyjścia. Działające aplikacje pozostają bez zmian.
