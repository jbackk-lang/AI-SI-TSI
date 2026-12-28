from pathlib import Path
import json,re,shutil,subprocess
W=Path(__file__).resolve().parent;R=W/'packed-memory-20261024';D=W/'publish-readmes-20261023/AI-SI-TSI';L=Path('C:/Users/jback/Downloads/a/AI-SI-TSI')
integration=json.loads((R/'integration-checks.json').read_text());neural=json.loads((R/'neural-checks.json').read_text())
assert integration['correct']==integration['total']==14 and neural['identical']==neural['cases']==4
name='docs/PAMIEC_BITOWA_TFU_2026-10-24.md'
doc='''# Pamięć bitowa T/F/U — 24 października 2026

Wariant został podłączony do testowej ścieżki rozmowy rozwijanego modelu TSI. Panel użytkownika, MUZ, walidator i ich wagi pozostają bez zmian.

Zapis przechowuje oryginalne ramki znaczeniowe oraz cztery dwubitowe statusy ról. U=00, F=01, T=10, a 11 jest kodem zarezerwowanym. Adresy 252–255 pozostają kodami sterującymi PC_TIMDR. Kolejne strony po 252 pozycje zapobiegają kolizjom adresów w dłuższej pamięci. Nie zmniejszano precyzji liczb ani ułamków.

Generator otrzymuje odtworzoną, niezależną migawkę pamięci. Zapis następuje po zakończeniu odpowiedzi. Statusów nie podwyższa samo ponowne odczytanie wpisu lub wypowiedź modelu. Nowe ramki bez jawnej oceny ról mają statusy U.

## Sprawdzenia

- Kontrole integracji: **14/14** — w tym 600 ramek na trzech stronach adresowych, zachowanie ułamków, niezmienność migawki, wykrycie zmienionego źródła, odrzucenie kodu 11 oraz zachowanie statusów F/U między turami.
- Cztery porównania z rzeczywistym generatorem TSI i tymi samymi wagami: **4/4 identyczne odpowiedzi** przed i po podłączeniu.
- Poprawność odpowiedzi: **1/4 przed, 1/4 po**. Błąd przypisywania Kubie plecaka Jana nadal występuje. Wagi nie były aktualizowane w tej próbie.

Kodowanie działa bez utraty treści. Samo jego podłączenie nie poprawiło rozmowy. Sieć nie otrzymała w tym etapie nowego uczonego wejścia dla statusów bitowych; statusy służą do zapisu i odtwarzania pamięci. Kolejna integracja musi dotyczyć ich wykorzystania przez odczyt i generowanie, z osobnym sprawdzeniem odpowiedzi.

Model porównania: **23 542 811 parametrów**, kandydat po treningu z powtórkami. Swobodna rozmowa **nie osiągnęła wymaganego poziomu**.
'''
assert not re.search(r'C:[/\\]+Users',doc,re.I)
(D/name).write_text(doc,encoding='utf-8')
p=D/'README.md';s=p.read_text(encoding='utf-8')
s=s.replace('Nie jest jeszcze podłączony do rozmowy.','Jest podłączony w wariancie testowym: **14/14** kontroli pamięci; w czterech rozmowach poprawność pozostała **1/4 → 1/4**. [Zakres integracji](docs/PAMIEC_BITOWA_TFU_2026-10-24.md).')
p.write_text(s,encoding='utf-8')
shutil.copy2(p,L/'README.md');shutil.copy2(D/name,L/name)
subprocess.run(['git','add','--','README.md',name],cwd=D,check=True)
subprocess.run(['git','commit','-m','docs: record lossless ternary memory conversation integration'],cwd=D,check=True)
subprocess.run(['git','push','origin','HEAD'],cwd=D,check=True)
print('Dokumentacja integracji pamięci zapisana lokalnie i na GitHub.')
