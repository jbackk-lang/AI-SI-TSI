# Przekazanie błędów drugiej połowie — 2026-10-21

Test diagnostyczny czterech rzeczywistych błędów pierwszego rdzenia.
Drugi rdzeń otrzymał oryginalne źródła, pytanie i cytowany błędny szkic
z poleceniem jego poprawienia. Wzorcowa odpowiedź służyła wyłącznie ocenie.
Wybór drugiego rdzenia wymuszono na cały czas generowania odpowiedzi.

- Poprawne pełne odpowiedzi przed przekazaniem szkicu: 0/4.
- Poprawne pełne odpowiedzi po przekazaniu szkicu: 0/4.
- Dwa przypadki definicyjne nadal generowały powtarzające się fragmenty.
- Wszystkie wagi pozostały niezmienione; był to test korekty w kontekście,
  a nie trening ani trwałe uczenie.
- Cytowany szkic nie był interpretowany jako dodatkowe źródło.

Przykład: źródło mówiło „Renata ma mapę”, a pierwsza odpowiedź brzmiała
„Wiktor ma latarkę. [S2]”. Po poleceniu korekty drugi rdzeń odpowiedział
„Wiarkę. [S1]”. Sama zmiana oznaczenia źródła nie naprawiła treści.

Wniosek ograniczony do tej próby: druga połowa nie wykazała skutecznej
samokorekty. Samo przekazanie błędu nie wystarczyło. Ewentualny trening
korekty powinien używać odrębnych danych treningowych i świeżej próby
kontrolnej; tych czterech przypadków nie należy przedstawiać później jako
nieznanego testu po nauczeniu na nich.

Pełne odpowiedzi i kontrola niezmienności wag: error-handoff-report.json.
Eksperyment nie został włączony do działającego panelu TSI.
