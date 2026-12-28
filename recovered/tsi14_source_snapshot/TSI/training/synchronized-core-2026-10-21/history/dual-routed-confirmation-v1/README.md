# TSI: wytrenowany wariant dwóch sprzężonych rdzeni — 2026-10-21

Wariant badawczy ma dwa rdzenie wewnątrz jednego modułu, uczone sprzężenie
ich reprezentacji, macierz pytanie–źródło oraz wytrenowany przepływ od
wyboru źródła do dekodera. Automatyczny selektor wybiera jedną połówkę
przed odpowiedzią i utrzymuje ten wybór przez całą odpowiedź.

## Wynik przy zwykłym wywołaniu, bez wskazywania połówki

| Próba | Stan początkowy | Kontrola bez sprzężenia | Wariant sprzężony |
|---|---:|---:|---:|
| Osobne nowe zadania faktograficzne | 0/8 | 7/8 | 7/8 |
| Wcześniejsza mieszana próba źródłowa | 1/16 | 8/16 | 8/16 |
| Dawne zadania językowe | 5/7 | 5/7 | 5/7 |

Próba nowych faktów zawiera osiem kombinacji osób, przedmiotów, kolejności
źródeł i pytań, niewykorzystanych w tym treningu ani do wyboru checkpointu.
Ta sama ósemka została najpierw oceniona z wymuszeniem drugiej połowy,
a następnie ponownie z automatycznym wyborem po kalibracji selektora na
danych treningowych. Nie jest to osiem nowych przypadków przy każdym
powtórzeniu. Wcześniejsze próby służyły porównaniom podczas rozwoju.

Przy wymuszonej drugiej połówce dwie wcześniejsze ósemki korekty faktów
osiągnęły 8/8 i 8/8; osobna ósemka potwierdzająca osiągnęła 7/8.
Początkowa połówka z wymuszonym wyjściem miała na tej ostatniej 1/8,
a początkowy automatyczny wybór 0/8. To wyjaśnia różnicę punktu wyjścia.

**Nie wykazano przewagi samego sprzężenia:** kontrola bez sprzężenia ma
te same wyniki pełnych odpowiedzi. Potwierdzona poprawa dotyczy całego
zmienionego przepływu odczytu i generowania, względem wersji początkowej.
Nie należy przypisywać jej wyłącznie podwojeniu modelu lub sprzężeniu.

## Co zmieniono i wytrenowano

1. Druga połowa uczyła się na rzeczywistych błędach pierwszej. Materiał
   poszerzono do 144 przykładów: 16 rzeczywistych błędnych szkiców oraz
   128 syntetycznych przypadków z jawnymi faktami, różnymi błędami i
   poprawnymi szkicami. Syntetyczne szkice nie są przedstawiane jako
   rzeczywiste odpowiedzi pierwszego rdzenia.
2. Wykonano 80 porównywalnych kroków treningu drugiej połowy i sprzężenia,
   400 kroków kalibracji starego wyboru źródła oraz 600 kroków uczenia
   macierzy pytanie–źródło. Te etapy nie były jednakowym treningiem całej
   sieci: kalibracje trenowały wybrane części przy zamrożonym tle.
3. Wytrenowano projekcję wyniku czytnika do dekodera (200 kroków),
   macierz pozycji kopiowania (400) oraz zmieniony podział uwagi (200).
   W tych etapach trenowano projekcję i mechanizm kopiowania; duże
   reprezentacje obu rdzeni i czytnik pozostawały zamrożone.
4. Wybór źródła nie jest ponownie rozstrzygany przez globalną normalizację
   wszystkich pozycji. Uwaga jest normalizowana wewnątrz każdego źródła,
   a źródła łączone według wyuczonego wyboru, z uczoną siłą wpływu
   prawdopodobieństw (temperaturą). W diagnostyce stary mechanizm
   potrafił przypisać 98,7% pewności źródłu S2, a skierować 59,5% uwagi
   kopiowania do S1. Nowe testy sprawdzają zgodność tych mas.
5. Na końcu kalibrowano wyłącznie 18 parametrów selektora (500 kroków,
   zachowano krok 50 według walidacji). Czytnik i rdzenie nie zmieniały
   wtedy wag. Selektor otrzymuje tylko dane dostępne przed odpowiedzią;
   sprawdzono niezależność jego cech od sufiksu odpowiedzi treningowej.

Uczenie było nadzorowane. Odpowiedzi wzorcowe służyły gradientom na
materiale treningowym i ocenie na kontroli; nie były podawane modelowi
podczas wnioskowania. Nie dodano słownika gotowych odpowiedzi do działania
programu. Parser identyfikuje strukturalne role pytania, źródła i cytowanego
szkicu. Wzorce zadań syntetycznych należą do danych treningowych.

Uczony udział pierwszej połowy w reprezentacji drugiej wynosi
**9.677%**. Pierwsza połowa była później punktem
odniesienia; nie trenowano jej równocześnie w opisanych nowych etapach.
Wyniki nie dowodzą rezonansu ani samoczynnego uczenia podczas rozmowy.

## Ograniczenia i stan wdrożenia

To mała próba krótkich, ustrukturyzowanych tekstów. W mieszanej próbie
zadania definicyjne nadal mają **0/8**. Uogólnienie na szeroką
rozmowę, długie dokumenty i inne domeny nie zostało tym badaniem potwierdzone.
Dwa dawne zadania swobodnego pisania/wyjaśniania pozostają niezaliczone.

Nowe macierze odczytu korzystają z ról dokumentu, m.in. oznaczeń Pytanie,
Źródło i Użytkownik. Nie są uniwersalnym parserem dowolnej rozmowy.
Wersja obsługuje S1 i S2 oraz kontekst 512 tokenów; nie obcina po cichu
zbyt długiego wejścia. Macierz pozycji ma zakres 64×64, z ograniczaniem
indeksów dla dalszych pozycji; długie odpowiedzi nie były tu oceniane.

Wszystkie próby potwierdzające odbyły się bez zmian wag. W zapisanych
kontrolach nie utracono żadnej wcześniej poprawnej odpowiedzi. Sprawdzono
zgodność po ponownym wczytaniu, brak kopiowania spoza źródeł i zachowanie
natywnego rozkładu dekodera przy wejściu bez źródeł. Te kontrole nie
oznaczają certyfikacji całej aplikacji.

**Model pozostaje wariantem badawczym. Panel oraz publiczne repozytoria
nie zostały zmienione. Nie przygotowano nowego ZIP-a portable.**

## Parametry i pliki

- Liczba parametrów: **9,994,820**.
- Checkpoint: **40,327,157 bajtów**, około
  **40.33 MB / 38.46 MiB**.
  To rozmiar wag z metadanymi, nie całego środowiska portable.
- SHA-256 modelu: `a36c5df0e5ff03a64508065d3b006145224c46d8a4f60b3a81d394d98a589661`.
- `artifacts/model.pt`: sprzężony wariant po kalibracji automatycznego wyboru.
- `artifacts/control.pt`: porównanie bez sprzężenia.
- `code/load_model.py`: lokalny odczyt w otaczającym projekcie TSI; korzysta
  z jego pakietu `tsi_shared` oraz środowiska PyTorch. Nie jest to samodzielny
  pakiet z dołączonym Pythonem i wszystkimi zależnościami.
- `history/`: protokoły, przebiegi, dane treningowe i pełne odpowiedzi.
  Surowe checkpointy pośrednie pozostają w roboczym katalogu eksperymentów.

Przy pracy z katalogu `code`:

```python
from load_model import load_model
model = load_model()
reply = model.answer("Źródła:\n[S1] Ada ma mapę.\n[S2] Marek ma bilet.\nPytanie: Co ma Ada?")
print(reply["text"])
```

`device="auto"` wybiera urządzenie dostępne w zainstalowanym PyTorch.
Próby opisane tutaj wykonano na CPU. Sam odczyt oraz odpowiedź nie
aktualizują wag; kontynuacja treningu jest osobnym działaniem.
