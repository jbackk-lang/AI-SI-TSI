from pathlib import Path
import json,os
W=Path(__file__).resolve().parent;D=W/'publish-readmes-20261023/AI-SI-TSI';APP=Path((str(__import__('pathlib').Path(__file__).resolve().parents[1] / 'tsi_general')));R=W/'lexicon-conversation-fix-20261025'
live=json.loads((R/'live-checks.json').read_text(encoding='utf-8'));assert live['passed']==live['total']==14
old=(D/'README.md').read_text(encoding='utf-8')
archive=D/'docs/archiwum/README_before_lexicon_2026-10-25.md'
if not archive.exists():archive.write_text(old,encoding='utf-8')
exclude={'.git','__pycache__','.pytest_cache','training','backups','runtime','tests','archiwum','archive','.venv','venv'}
total=count=0;errors=[]
for folder,dirs,files in os.walk(APP,followlinks=False,onerror=lambda e:errors.append(type(e).__name__)):
 dirs[:]=[name for name in dirs if name not in exclude and not (Path(folder)/name).is_symlink()]
 for name in files:
  path=Path(folder)/name
  if not path.is_symlink():total+=path.stat().st_size;count+=1
assert not errors,errors
measurement=dict(date='2026-10-25',application_files=count,application_bytes=total,application_MB=round(total/1e6,3),application_exclusions=sorted(exclude),environment_included=False,read_errors=0)
(D/'docs/POMIAR_APLIKACJI_2026-10-25.json').write_text(json.dumps(measurement,ensure_ascii=False,indent=2),encoding='utf-8')
section='''## Słowa, znaczenia i lekcje tematyczne

**Wdrożono w lokalnym TSI:** sieć słownika z **114 215 hasłami**, **172 772 oddzielnymi znaczeniami**, **733 529 relacjami** i **60 730 powiązaniami tematycznymi**. Formy odmiany prowadzą do hasła, znaczenia i źródła. Relacje bez przypisanego znaczenia pozostają oddzielne. Baza zawiera również nazwy własne i imiona.

TSI przyjmuje wyjaśnienie nieznanego słowa w rozmowie i zachowuje je dla danego profilu oraz tematu. Przy wieloznaczności przedstawia znaczenia do wyboru. Odpowiedź „nie wiem” pozostawia znaczenie nierozstrzygnięte. Schowek słów pozwala sprawdzić źródło, wybrać znaczenie i cofnąć zmianę.

Gotowe zaplecze lekcji zapisuje temat, materiał, źródło, słowa i skrót z zachowanych fragmentów. Sprawdzono pobranie materiału o trójkącie. **Panel lekcji pozostaje do przygotowania**; stara internetowa pętla treningu wag nie została wznowiona.

Testy: **13/13** przebiegów wyjaśniania słów, **10/10** lekcji oraz **14/14** kontroli działającej aplikacji. Swobodna rozmowa **nie osiągnęła wymaganego poziomu**. [Przebiegi i zakres sprawdzeń](docs/SLOWNIK_I_LEKCJE_TSI_2026-10-25.md).

'''
old=old.replace('| Słownik offline | 114 215 haseł, 125 720 wpisów, 1 437 842 powiązania form odmiany; znaczenia, przykłady i źródła |','| Słownik offline | 114 215 haseł, 172 772 znaczenia, 1 437 842 powiązania form; ścieżki znaczeń, przykłady i źródła |')
old=old.replace('## Trwała pamięć\n',section+'## Trwała pamięć\n',1)
start=old.index('## Ostatni trening — 25 października');end=old.index('## Model i rozmiar',start)
old=old[:start]+old[end:]
old=old.replace('Ostatni pomiar z 23 października: **1 989,89 MB**, bez środowiska Pythona, treningów i kopii',f'Pomiar z 25 października: **{total/1e6:,.2f} MB**, bez środowiska Pythona, zapisów użytkownika, treningów i kopii'.replace(',', ' ').replace('.',','))
old=old.replace('[Dokładny wcześniejszy pomiar katalogu](docs/POMIAR_TSI_2026-10-23.json)','[Aktualny pomiar katalogu](docs/POMIAR_APLIKACJI_2026-10-25.json)')
old=old.replace('| `słownik: państwo` | Znaczenia offline |','| `słownik: państwo` | Znaczenia offline |\n| `Co oznacza zamek?` → `2` | Wybór znaczenia w rozmowie |\n| `Co oznacza glipnovar?` → `Glipnovar to lokalna nazwa przycisku startowego.` | Wyjaśnienie nowego słowa |')
(D/'README.md').write_text(old,encoding='utf-8')
detail='''# Słownik znaczeń i lekcje TSI — 25 października 2026

## Stan wdrożenia

Sieć słownika, schowek oraz przyjmowanie wyjaśnień działają w lokalnym ogólnym TSI. Zaplecze lekcji jest dostępne przez API; panel nauki zostawiono na później. MUZ, walidator i portable nie otrzymały tych zmian. Wagi sieci pozostały bez zmian, odczyt F/U jest wyłączony, trening gotowych odpowiedzi zatrzymany.

## Struktura słownika

| Warstwa | Liczba |
|---|---:|
| Hasła po normalizacji | 114 215 |
| Wpisy gramatyczne | 125 720 |
| Znaczenia | 172 772 |
| Relacje | 733 529 |
| Relacje bez indeksu znaczenia, przechowywane oddzielnie | 436 196 |
| Powiązania tematyczne | 60 730 |
| Powiązania form odmiany | 1 437 842 |
| Wpisy nazw własnych, obejmujące też nazwy miejsc | 9 350 |
| Wpisy wyraźnie oznaczające imiona w definicji | 1 900 |

Nowa baza grafu zajmuje 153 186 304 B. Korzysta z istniejącej bazy form odmiany. Relacje bez indeksu znaczenia nie są dowodem dotyczącym konkretnego znaczenia. Ranking wskazówek kontekstowych nie wybiera sam znaczenia za użytkownika.

Źródło: [polski eksport Wikisłownika przez Kaikki/Wiktextract](https://kaikki.org/dictionary/rawdata.html). Zachowano autorstwo, odnośniki do haseł i warunki ponownego wykorzystania tekstów Wikimedia. Nie importowano rejestru imion PESEL ani nowej listy frekwencyjnej. Liczba haseł nie oznacza liczby słów powszechnie używanych.

## Naprawiony przebieg rozmowy

Wcześniej TSI po otrzymaniu wyjaśnienia ponownie pytała o to samo słowo. Po zmianie przebieg w działającej aplikacji był następujący:

1. „Co oznacza glipnovar?” — prośba o znaczenie.
2. „Glipnovar to lokalna nazwa przycisku startowego.” — zapis wyjaśnienia użytkownika.
3. „Co oznacza glipnovar?” — „lokalna nazwa przycisku startowego.”

Wyjaśnienie jest przypisane do profilu i tematu, z oznaczeniem pochodzenia od użytkownika. Nie trafia do treningu wag ani do pamięci jako niezależnie potwierdzony fakt o świecie. „Nie wiem” nie staje się definicją. „Co oznacza zamek?” przedstawia oddzielne znaczenia; numer 2 wybrał mechanizm zamykający drzwi i szuflady. Pytanie o termin spotkania nadal kończy się prośbą o brakujące dane.

## Lekcje tematyczne

Lekcja zachowuje temat, treść materiału, datę, adres źródła oraz skrót kontrolny treści. Zawiera listę słów i odnośniki do schowka, a po potwierdzeniu znaczenia odczytuje je ponownie. Tematy oraz profile mają oddzielne zapisy.

Skrót jest wyciągiem z początkowych akapitów lub zdań materiału. W pierwszej próbie ranking fragmentów listy urwał kontekst definicji; poprawiono zachowanie całych akapitów. Nie jest to jeszcze samodzielna synteza znaczenia tematu przez generator.

Próba internetowa: [Trójkąt — Wikipedia](https://pl.wikipedia.org/wiki/Tr%C3%B3jk%C4%85t). TSI pobrała materiał, zachowała definicję wprowadzającą i pełną listę jej warunków. Samo pobranie źródła nie nadaje mu statusu zweryfikowanego faktu.

## Wyniki

| Sprawdzian | Wynik | Zakres |
|---|---:|---|
| Sieć znaczeń | 21/21 | Oddzielne znaczenia, formy, nazwy, trwałość i cofanie |
| Dialog wyjaśnień | 13/13 | Zapis, odczyt, profile, tematy, odmowa i zmiana kontekstu |
| Lekcje | 10/10 | Źródło, zachowanie tekstu, nieznane słowo, trwałość i izolacja |
| Działająca aplikacja | 14/14 | Rzeczywista rozmowa, wybór znaczenia, rachunek, brak terminu, API lekcji i pobranie Wikipedii |

Są to kontrole wymienionych przebiegów. Swobodna rozmowa nie osiągnęła wymaganego poziomu. Kolejny etap: odczyt właściwości i zależności z definicji, pytania do treści lekcji oraz bardziej elastyczne parafrazy. Panel lekcji później.
'''
(D/'docs/SLOWNIK_I_LEKCJE_TSI_2026-10-25.md').write_text(detail,encoding='utf-8')
history=D/'HISTORIA_TSI.md'
history.write_text(history.read_text(encoding='utf-8')+'\n\n## 25 października — słownik i lekcje tematyczne\n\nPrzebudowano zapis znaczeń, zachowując oddzielne gałęzie i źródła. Naprawiono zapętlenie pytania po wyjaśnieniu nowego słowa. Wdrożono zaplecze lekcji, panel odłożono. Wyniki: dialog 13/13, lekcje 10/10, aplikacja 14/14. Bez nowych wag. [Opis i testy](docs/SLOWNIK_I_LEKCJE_TSI_2026-10-25.md). [README przed zmianą](docs/archiwum/README_before_lexicon_2026-10-25.md).\n',encoding='utf-8')
for name in ['README.md','HISTORIA_TSI.md','docs/SLOWNIK_I_LEKCJE_TSI_2026-10-25.md','docs/POMIAR_APLIKACJI_2026-10-25.json']:
 text=(D/name).read_text(encoding='utf-8');assert not any(w in text for w in ('C:/Users','C:\\Users','file://')),name
print(json.dumps(measurement,ensure_ascii=False))
