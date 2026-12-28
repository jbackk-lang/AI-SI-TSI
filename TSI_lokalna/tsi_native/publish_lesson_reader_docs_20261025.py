from pathlib import Path
import json
W=Path(__file__).resolve().parent;D=W/'publish-readmes-20261023/AI-SI-TSI';R=W/'lesson-reader-20261025'
for name,total in [('checks.json',12),('quantity-checks.json',23),('live-checks.json',10)]:
 result=json.loads((R/name).read_text(encoding='utf-8'));assert result['passed']==result['total']==total
readme=D/'README.md';text=readme.read_text(encoding='utf-8');anchor='## Trwała pamięć\n';assert text.count(anchor)==1
section='''### Pytania do materiału lekcji

Podłączono odczyt relacji **obiekt → właściwość → liczba**. Z materiału „Trójkąt ma trzy boki. Kwadrat ma cztery boki.” TSI odpowiada odpowiednio „trzy boki” i „cztery boki”, z odnośnikiem do zapisanego źródła. Przy innych pytaniach korzysta z istniejącego odczytu ról albo wskazuje powiązany fragment. Brak właściwości oraz sprzeczne wartości wymagają doprecyzowania.

Sprawdzono **23/23** warianty relacji, **12/12** pytań do lekcji i **10/10** kontroli działającej aplikacji. Obsługa jest podłączona do API lekcji i rozmowy z identyfikatorem wybranej lekcji; wybór lekcji w panelu pozostaje do wykonania. Wagi nie były trenowane. [Zakres i przykłady](docs/PYTANIA_DO_LEKCJI_TSI_2026-10-25.md).

'''
assert '### Pytania do materiału lekcji' not in text;readme.write_text(text.replace(anchor,section+anchor,1),encoding='utf-8')
detail='''# Pytania do lekcji TSI — 25 października 2026

## Co wdrożono

Zaplecze lokalnego TSI obsługuje pytania do wskazanej lekcji. Połączenie rozmowy używa identyfikatora lekcji; panel wyboru nie został jeszcze przygotowany. Każde wyszukiwanie jest ograniczone do materiału i profilu użytkownika.

Odczyt korzysta z trzech mechanizmów:

1. Matryca obiektu, właściwości i liczby dla prostych zdań z czasownikiem „mieć”. Analizuje odmianę, przypadki, zgodność liczby oraz liczebniki z istniejącego modułu liczb. Obsługuje np. „Pająk ma osiem nóg”, „Pudełko ma 6 ścian” i „Pudełko ma dwadzieścia trzy ściany”. Nie zawiera osobnych zapisanych odpowiedzi dla figur.
2. Dotychczasowy odczyt ról i warunków, np. „Komu Anna daje książkę?” oraz wersja z przeczeniem.
3. Wyszukiwanie fragmentów przez wspólne formy podstawowe słów. Ten tryb przedstawia cytat; samo podobieństwo słów nie jest oznaczane jako potwierdzona odpowiedź.

Odpowiedź zawiera identyfikator lekcji, skrót kontrolny materiału, źródło oraz wykorzystane fragmenty. Dotyczy treści materiału, a nie niezależnej oceny jego prawdziwości. Przy kilku znaczeniach lub sprzeczności TSI zachowuje rozróżnienie.

## Rzeczywista rozmowa przez aplikację

Materiał: „Trójkąt ma trzy boki. Kwadrat ma cztery boki.”

| Pytanie | Odpowiedź |
|---|---|
| Ile boków ma trójkąt? | trzy boki. |
| Ile boków ma kwadrat? | cztery boki. |
| Ile waży trójkąt? | Prośba o brakującą informację; brak wymyślonej masy |

Po podaniu materiału z dwiema różnymi liczbami boków TSI poprosiła o wybór wariantu. Zachowano działanie wyjaśnień nowych słów, rachunku 2 + 8 oraz odmowy podania nieznanego terminu spotkania.

## Sprawdziany

| Sprawdzian | Wynik |
|---|---:|
| Pytania do lekcji, izolacja profili, brak danych, przeczenie i fragmenty list | 12/12 |
| Zmiana obiektu, liczby, szyku; sprzeczności; pytanie w źródle; ujemna liczba; błędna odmiana | 23/23 |
| API i rozmowa działającej aplikacji | 10/10 |

Formy „koła/kół” mają w analizatorze kilka dopuszczalnych znaczeń. Ten przypadek pozostawiono nierozstrzygnięty; nie wybierano znaczenia na siłę. Pełne złożone zdania i dowolne parafrazy wymagają dalszego rozwinięcia.

W krótkim sprawdzianie pierwsze wywołanie wraz z inicjalizacją zajęło około 2,5 s, kolejne około 2–24 ms. To pomiar modułu na krótkich materiałach, nie czas pełnej rozmowy ani dużej lekcji.

Wagi i panel pozostały bez zmian. Nie wznowiono internetowej pętli treningu gotowych odpowiedzi.
'''
(D/'docs/PYTANIA_DO_LEKCJI_TSI_2026-10-25.md').write_text(detail,encoding='utf-8')
history=D/'HISTORIA_TSI.md';history.write_text(history.read_text(encoding='utf-8')+'\n\n## 25 października — pytania do lekcji\n\nPodłączono matrycę obiekt–właściwość–liczba, istniejący odczyt ról i wyszukiwanie fragmentów przez formy podstawowe. Wyniki: 23/23 relacje, 12/12 pytania do lekcji i 10/10 kontrole HTTP. Wagi bez zmian, panel później. [Zakres](docs/PYTANIA_DO_LEKCJI_TSI_2026-10-25.md).\n',encoding='utf-8')
for name in ['README.md','HISTORIA_TSI.md','docs/PYTANIA_DO_LEKCJI_TSI_2026-10-25.md']:
 body=(D/name).read_text(encoding='utf-8');assert not any(s in body for s in ['C:/Users','C:\\Users','file://'])
print('Prepared current README and lesson reader results.')
