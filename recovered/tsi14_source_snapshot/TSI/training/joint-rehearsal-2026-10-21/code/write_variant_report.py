"""Write a measured, local-only research report from completed evaluations."""
from pathlib import Path
import json
W=Path(__file__).resolve().parent;OUT=W/'dual-routed-confirmation-v1'
r=json.loads((OUT/'report.json').read_text(encoding='utf-8'));a=json.loads((OUT/'audit.json').read_text(encoding='utf-8'))
rows=r['results'];initial=rows['initial_coupled']['summary'];final=rows['coupled']['summary'];control=rows['control']['summary']
def score(values,key):return f"{values[key]['correct']}/{values[key]['n']}"
mixed=json.loads((OUT/'coupled-original_mixed_sources.json').read_text(encoding='utf-8'))
definitions=[v for v in mixed if v.get('kind')=='source_definition']
definition_score=f"{sum(v['exact'] for v in definitions)}/{len(definitions)}"
text=f'''# TSI: wytrenowany wariant dwóch sprzężonych rdzeni — 2026-10-21

Wariant badawczy ma dwa rdzenie wewnątrz jednego modułu, uczone sprzężenie
ich reprezentacji, macierz pytanie–źródło oraz wytrenowany przepływ od
wyboru źródła do dekodera. Automatyczny selektor wybiera jedną połówkę
przed odpowiedzią i utrzymuje ten wybór przez całą odpowiedź.

## Wynik przy zwykłym wywołaniu, bez wskazywania połówki

| Próba | Stan początkowy | Kontrola bez sprzężenia | Wariant sprzężony |
|---|---:|---:|---:|
| Osobne nowe zadania faktograficzne | {score(initial,'independent_new_facts')} | {score(control,'independent_new_facts')} | {score(final,'independent_new_facts')} |
| Wcześniejsza mieszana próba źródłowa | {score(initial,'original_mixed_sources')} | {score(control,'original_mixed_sources')} | {score(final,'original_mixed_sources')} |
| Dawne zadania językowe | {score(initial,'old_language')} | {score(control,'old_language')} | {score(final,'old_language')} |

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
**{a['learned_strength']*100:.3f}%**. Pierwsza połowa była później punktem
odniesienia; nie trenowano jej równocześnie w opisanych nowych etapach.
Wyniki nie dowodzą rezonansu ani samoczynnego uczenia podczas rozmowy.

## Ograniczenia i stan wdrożenia

To mała próba krótkich, ustrukturyzowanych tekstów. W mieszanej próbie
zadania definicyjne nadal mają **{definition_score}**. Uogólnienie na szeroką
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

- Liczba parametrów: **{a['parameters']:,}**.
- Checkpoint: **{a['checkpoint_bytes']:,} bajtów**, około
  **{a['checkpoint_bytes']/1e6:.2f} MB / {a['checkpoint_bytes']/2**20:.2f} MiB**.
  To rozmiar wag z metadanymi, nie całego środowiska portable.
- SHA-256 modelu: `{a['checkpoint_sha256']}`.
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
reply = model.answer("Źródła:\\n[S1] Ada ma mapę.\\n[S2] Marek ma bilet.\\nPytanie: Co ma Ada?")
print(reply["text"])
```

`device="auto"` wybiera urządzenie dostępne w zainstalowanym PyTorch.
Próby opisane tutaj wykonano na CPU. Sam odczyt oraz odpowiedź nie
aktualizują wag; kontynuacja treningu jest osobnym działaniem.
'''
(OUT/'README.md').write_text(text,encoding='utf-8')
print('Local measured report written.')
