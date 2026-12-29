# Dwa rdzenie w jednym module — stan eksperymentu

Moduł zawiera dwa niezależne rdzenie, początkowo o identycznych wagach,
oraz uczony wybór jednego rdzenia przed rozpoczęciem odpowiedzi. Wybrana
połowa pozostaje stała przez całą odpowiedź. Parametry: 9 916 222 łącznie,
wobec 4 958 102 w pojedynczym rdzeniu. Każda połowa ma własną pamięć wag.

Identyczność początkową i niezależność pamięci sprawdzono automatycznie.
Podczas treningu zwykły dropout prowadził do różnych gradientów; nie
nadawano połówkom ręcznych ról ani dodatkowego szumu wag. W zapisanym
modelu odległość L2 pomiędzy wagami połówek wynosi 0,3634569.

Po 40 wspólnych minibatchach zachowano model z kroku 10 na podstawie
straty walidacyjnej i kontroli dawnych umiejętności. Następnie uczono
wyłącznie router na 80 przykładach treningowych; rdzenie były zamrożone.
Router korzysta ze źródeł i entropii przewidywań dostępnych przed odpowiedzią,
bez dostępu do poprawnej odpowiedzi. Zachowano krok kalibracji 150.
Ta dodatkowa kalibracja oznacza, że końcowe porównanie nie ma identycznego
budżetu uczenia routera i pojedynczego modelu.

## Odpowiedzi generowane, nie tylko strata treningowa

| Próba | Pojedynczy rdzeń po treningu | Dwa rdzenie z wyborem |
|---|---:|---:|
| Pełne poprawne odpowiedzi źródłowe | 1/16 | 1/16 |
| Poprawny wybór źródła przez głowicę | 8/16 | 8/16 |
| Poprawne cytowanie źródła | 5/16 | 5/16 |
| Zachowane dawne zadania językowe | 5/7 | 5/7 |
| Wcześniej poprawne odpowiedzi utracone | 0 | 0 |

W próbie źródłowej router wybrał pierwszą połowę 13 razy, drugą 3 razy.
W dawnych zadaniach odpowiednio 1 i 6 razy. Konstrukcja i wybór wyjścia
działają, ale ta próba nie wykazała poprawy jakości odpowiedzi.

Samokorekta czterech błędów bez treningu dała 0/4; szczegóły w
ERROR_HANDOFF.md i error-handoff-report.json. Wagi w tej próbie nie zmieniały
się. Parser nowego interfejsu rozróżnia nagłówki źródeł od cytowanych szkiców;
nie oznacza to zmiany wszystkich czytników w działających aplikacjach.

Moduł pozostaje eksperymentalny. Nie zastąpił modelu w działającym panelu.
Osobny trening korekty drugiej połowy ma własny katalog wyników
dual-error-correction-v1 i nie nadpisuje tego eksperymentu.
