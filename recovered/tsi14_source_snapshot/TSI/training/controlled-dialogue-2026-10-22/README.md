# Sterowane uczenie wypowiedzi — 22.10.2026

Do wspólnej reprezentacji dwóch zachowanych rdzeni dołączono uczoną warstwę wypowiedzi: dwa bloki przyczynowego transformera i odczyt słownika (1 285 376 parametrów). Rdzenie oraz dotychczasowy tor pracy ze źródłami nie zostały zmienione.

Sterownik uczy w krótkich seriach i ocenia wygenerowane odpowiedzi na przykładach uczących. Decyzja nie opiera się na NLL. Pogorszenie powoduje przywrócenie wag i stanu Adam oraz zmniejszenie tempa nauki. Ochrona pojedynczej odpowiedzi ogranicza ukrywanie regresji w średniej.

Po dwóch seriach uzyskano cztery pełne poprawne odpowiedzi na czterech ćwiczonych przykładach: doprecyzowanie zebrania, doprecyzowanie porównania, odczyt koloru plecaka i aktualizacja godziny po poprawce. To zapamiętanie/przyswojenie przykładów uczących, nie dowód generalizacji na dowolne rozmowy. Nie zmieniono modelu aktywnego w panelu. Raport zawiera pełne odpowiedzi przed i po, historię decyzji i potwierdzenie niezmienionych wag rdzenia.

Zewnętrzne rozmowy OpenAssistant: warunki w SOURCE_LICENSE. Autorskie przykłady uczące są oznaczone w curated.json. Ten katalog jest lokalnym zapisem treningu; nie opublikowano kodu ani wag.
