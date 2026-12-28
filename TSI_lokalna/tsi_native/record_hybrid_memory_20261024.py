from pathlib import Path
import json
W=Path(__file__).resolve().parent;R=W/'hybrid-memory-20261024';D=W/'publish-readmes-20261023/AI-SI-TSI'
checks=json.loads((R/'latest-checks.json').read_text());before=json.loads((R/'neural-v2/result.json').read_text());after=json.loads((R/'neural-trained/result.json').read_text());training=json.loads((R/'trained-readout/result.json').read_text())
old=json.loads((R/'neural-v2/answers.json').read_text(encoding='utf-8'));new=json.loads((R/'neural-trained/answers.json').read_text(encoding='utf-8'))
b=before['summary']['hybrid'];a=after['summary']['hybrid'];compat=after['source_present_compatibility']
lines=['# Pamięć trwała T/F/U i rekurencyjna pamięć robocza — 24 października 2026','',
'## Co połączono','',
'Istniejący inkubator SQLite pozostaje jedynym trwałym magazynem. Most odczytuje wybrany temat i profil, dołącza pakowane statusy T/F/U, a następnie zasila rekurencyjną pamięć roboczą reprezentacjami potwierdzonych źródeł. Generator korzysta z niezmiennego widoku do końca odpowiedzi. Jego wypowiedzi nie są automatycznie zapisywane jako fakty.', '',
'T/F/U opisuje status zapisu, interpretacji i decyzji użytkownika. Trwałość wynika z zapisu na dysku. Rekurencja pracuje na pomocniczych stanach w RAM; przyspieszenia odpowiedzi nie potwierdzono.', '',
'## Zasady aktualizacji','',
'- Konflikt lub nowy nierozstrzygnięty zapis blokuje użycie starszej wartości w danym miejscu pamięci.',
'- Odrzucenie usuwa ślad roboczy; treść odrzuconego źródła nie trafia do generatora jako potwierdzony fakt.',
'- Zatwierdzona poprawka odtwarza stan z nowej wersji, bez mieszania sprzecznych wartości.',
'- Powtórka użytkownika może podtrzymać stan; samo pytanie lub odczyt nie zwiększa liczby powtórek.',
'- Pauza, zamknięcie tematu, cofanie decyzji i czyszczenie pamięci są respektowane przez nowy tor.',
'- Pamięć robocza ma osobne zakresy profilu, tematu i wersji enkodera. Wyrzucenie starego zakresu z RAM pozostawia zapis na dysku.', '',
'Nowy tor badawczy wymaga jawnie wybranego tematu. Nie sprawdzano automatycznego rozpoznawania tematów. Wariant ma konfigurowalne granice: 4096 rekordów widoku tematu, 64 potwierdzone miejsca robocze i 16 zakresów w RAM. Przekroczenie granic widoku wymaga zawężenia tematu; nie ucina źródeł po cichu.', '',
'## Sprawdzenie połączenia','',
f"Kontrole SQLite, statusów i pamięci roboczej: **{checks['passed']}/{checks['total']}**. Sprawdzono ponowne uruchomienie, konflikty, poprawki, odrzucenia, cofanie, izolację tematów i profili, niezmienny widok odpowiedzi, ograniczanie RAM oraz odświeżenie po zmianie enkodera.", '',
'Pierwszy przebieg wykrył błąd: wejście statusu wymagało źródła S2 także wtedy, gdy źródło celowo wycofano. Rozdzielono status warstwy wyjściowej od podawania treści źródła. Zachowano dotychczasowy interfejs źródeł.', '',
'## Trening i pełne odpowiedzi','',
f"Uczono tylko istniejącą warstwę odczytu statusu, na {training['teacher_prefix_total']} przykładach: 16 z treścią źródła wyłączoną oraz 36 powtórek poprzedniego interfejsu F/U. Enkodery, pozostały generator i sześć macierzy reguł zachowano. Liczba parametrów pozostała **{training['parameters']:,}**, plik wag **{training['checkpoint_MB']:.3f} MB**. Potwierdzony T i brak statusu nadal omijają tę warstwę; ich wagi pozostały identyczne.", '',
f"Pod prawidłowym początkiem odpowiedzi: **{training['teacher_prefix_before']}/{training['teacher_prefix_total']} → {training['teacher_prefix_after']}/{training['teacher_prefix_total']}**. Oddzielne, pełne odpowiedzi F/U dla trzech imion: **{training['actual_exact']}/{training['actual_total']}**. Wyniku przy podanym początku nie traktujemy jako swobodnej rozmowy.", '',
'| Próba całego połączenia | Przed treningiem odczytu | Po treningu odczytu |', '|---|---:|---:|',
f"| Z pamięcią roboczą | {b['exact']}/{b['total']} | {a['exact']}/{a['total']} |",
f"| Z samą pamięcią trwałą | {before['summary']['without_recurrence']['exact']}/8 | {after['summary']['without_recurrence']['exact']}/8 |", '',
f"W każdym przebiegu sprawdzono dobór i wycofywanie źródeł w **{after['source_status_checks']}/{after['source_status_checks']}** odpowiedziach obu wariantów. Osobny sprawdzian poprzedniego interfejsu, z nadal podanym źródłem F/U: **{compat['exact']}/{compat['total']}** poprawnych pełnych odpowiedzi.", '',
'## Rzeczywiste odpowiedzi nowego połączenia','', '| Przypadek | Przed treningiem | Po treningu |', '|---|---|---|']
prior={v['case']:v for v in old if v['variant']=='hybrid'}
for row in new:
 if row['variant']=='hybrid':lines.append(f"| {row['case']} | {prior[row['case']]['answer'].replace('|',' / ')} | {row['answer'].replace('|',' / ')} |")
lines+=['', '## Oddzielne pytania F/U','', '| Imię | Status wartości / pozostałych ról | Odpowiedź |', '|---|---|---|']
for row in training['actual']:lines.append(f"| {row['name']} | {row['status']} / {row['other_roles']} | {row['answer']} |")
lines+=['', '**Wniosek:** połączono trwały zapis ze stanem roboczym i poprawiono odczyt F/U w części prób. Pomyłki dotyczące osób i odmiany pozostają. W tym zestawie sama rekurencja nie podniosła poprawności ponad wariant z pamięcią trwałą. Swobodna rozmowa **nie osiągnęła wymaganego poziomu**.', '',
'Nowe połączenie oraz wytrenowany odczyt pozostają w wariancie badawczym. Panel, MUZ, walidator i portable zachowują dotychczasowe wagi i obsługę pamięci. Publikacja zawiera dokumentację, bez kodu i wag.', '']
(D/'docs/PAMIEC_HYBRYDOWA_TSI_2026-10-24.md').write_text('\n'.join(lines),encoding='utf-8')
p=D/'README.md';text=p.read_text(encoding='utf-8');start=text.index('## Pamięć rekurencyjna — próba');end=text.index('## Model i rozmiar',start)
replacement=f"## Pamięć trwała i robocza — nowe połączenie\n\nW wariancie badawczym połączono istniejący inkubator z pakowanymi statusami T/F/U i rekurencyjną pamięcią roboczą. Poprawki, odrzucenia i konflikty wycofują stary ślad roboczy. Kontrole pamięci: **{checks['passed']}/{checks['total']}**. Po treningu odczytu pełne odpowiedzi w tym zestawie: **{b['exact']}/{b['total']} → {a['exact']}/{a['total']}**; osobne pytania F/U: **{training['actual_exact']}/{training['actual_total']}**. Swobodna rozmowa **nie osiągnęła wymaganego poziomu**. Nowego połączenia nie wdrożono do panelu ani portable. [Zakres i rzeczywiste odpowiedzi](docs/PAMIEC_HYBRYDOWA_TSI_2026-10-24.md).\n\n"
text=text[:start]+replacement+text[end:]
text=text.replace('| Kontrola ostatniego treningu | Chronione odpowiedzi **59/59**; pełne odpowiedzi nowego odczytu w rozmowie **1/6** |',f"| Kontrola nowego połączenia | Pamięć **{checks['passed']}/{checks['total']}**; pełne odpowiedzi po treningu odczytu **{a['exact']}/{a['total']}** |")
p.write_text(text,encoding='utf-8')
p=D/'HISTORIA_TSI.md';text=p.read_text(encoding='utf-8');text+='\n\n## 24 października — trwała pamięć T/F/U i rekurencyjna pamięć robocza\n\nPołączono istniejącą bazę inkubatora z pakowanymi statusami i pomocniczym stanem generatora. Naprawiono przekazywanie F/U bez odrzuconego źródła. Wykonano kontrolowany trening wyłącznie warstwy odczytu oraz sprawdzono pełne odpowiedzi i poprzedni interfejs. [Wyniki, zakres i odpowiedzi](docs/PAMIEC_HYBRYDOWA_TSI_2026-10-24.md). Wdrożone aplikacje i portable pozostały bez zmian.\n';p.write_text(text,encoding='utf-8')
print(json.dumps(dict(memory_checks=checks['passed'],before=b,after=a,status_answers=training['actual_exact'],status_total=training['actual_total'],compatibility=compat['exact']),ensure_ascii=False))
