"""Summarize actual H512 updates and full-answer retention results."""
from pathlib import Path
import json
W=Path(__file__).resolve().parent;OUT=W/'unfrozen-h512-wave-resume-v1'
r=json.loads((OUT/'report.json').read_text(encoding='utf-8'))
h=json.loads((OUT/'history.json').read_text(encoding='utf-8'))
audit=json.loads((OUT/'checkpoint-audit.json').read_text(encoding='utf-8'))
protocol=json.loads((OUT/'protocol.json').read_text(encoding='utf-8'))
lines=['# Uczenie odblokowanego H512 z falą — 2026-10-21','','## Zakres','','Dwie kopie tego samego własnego generatora otrzymały te same poprawki, minibatch po minibatch, oraz identyczne ziarna losowości. W jednej dodawano na wejściu pamięci superpozycję okresów 64 i 4 tokenów, o łącznym RMS 0,15 względem wejścia. W drugiej fali nie było. Ocena odbyła się po wyłączeniu fali.','','Odblokowano rzeczywistą warstwę GRU H512: **1 873 920 parametrów**. Łącznie uczono **4 218 917 parametrów**: dekoder, połączenia i H512. Pozostałe zachowane moduły i matryce pozostały zamrożone. Gradienty oraz zmiany wszystkich 8 tensorów H512 sprawdzono, a nie tylko zadeklarowano.','','## Przerwa i wznowienie','','Po ostrzeżeniu o limicie pierwszą serię zatrzymano po ostatniej zapisanej kontroli kroku 40. Dokładny ostatni krok optymalizatora pierwszej serii nie został zapisany. Przywrócono obie najlepsze kopie z kroku 20 i wykonano kroki 21–80 z nowymi optymalizatorami w obu ramionach. To porównanie po jednakowym restarcie, nie nieprzerwany trening z zachowanym stanem Adam. Odrzucone aktualizacje po pierwszym kroku 20 nie są liczone jako przyjęte uczenie.','','## Pełne odpowiedzi','','| Model | Pełne odpowiedzi ze źródłem | Wybór źródła | Poprawne cytowanie | Dawny zestaw językowy | Utracone wcześniej poprawne |','|---|---:|---:|---:|---:|---:|']
for arm,name in [('baseline','Przed uczeniem'),('control','Odblokowany H512 bez fali'),('wave','Odblokowany H512 z falą 64 + 4')]:
    row=r['results'][arm];s=row['sources'];old=row['old_language']
    lost=old.get('previously_correct_lost',0)
    lines.append(f"| {name} | {s['full_correct']}/{s['n']} | {s['source_correct']}/{s['n']} | {s['citation_correct']}/{s['n']} | {old['full_correct']}/{old['n']} | {lost} |")
lines+=['','## Kontrole w trakcie uczenia','','| Krok po wznowieniu | Błąd bez fali | Błąd po uczeniu z falą | Zachowane dawne decyzje bez fali / z falą |','|---|---:|---:|---:|']
for row in h['history']:
    a=row['arms']['control'];b=row['arms']['wave']
    lines.append(f"| {row['step']} | {a['dev_loss_without_wave']:.6f} | {b['dev_loss_without_wave']:.6f} | {a['old_fact_decisions_retained']}/64 / {b['old_fact_decisions_retained']}/64 |")
lines+=['',f"Wybrane kroki: bez fali {r['training']['selected']['control']}, z falą {r['training']['selected']['wave']}.",'','Dawne 64 decyzje dotyczą syntetycznego interfejsu faktów. Ten interfejs korzysta z H512 słabiej niż nowy tor pełnego tekstu; sam wynik 64/64 nie dowodzi zachowania wszystkich umiejętności. Osobno pokazano pełne odpowiedzi dawnego małego zestawu językowego.','','## Interpretacja']
a=r['results']['control']['sources'];b=r['results']['wave']['sources']
if b['full_correct']==a['full_correct']:lines+=['Fala nie zwiększyła liczby pełnych poprawnych odpowiedzi względem kontroli w tej próbie.']
elif b['full_correct']>a['full_correct']:lines+=[f"W tej próbie fala dała {b['full_correct']-a['full_correct']} dodatkowych pełnych odpowiedzi względem kontroli. To pojedynczy mały eksperyment, a nie potwierdzony rezonans ani dowód trwałej przewagi."]
else:lines+=['Kopia z falą podała mniej pełnych poprawnych odpowiedzi niż kontrola.']
for arm,name in [('control','Bez fali'),('wave','Z falą')]:
    disagreement=sum(row['exact'] and not row['correct_selection'] for row in r['results'][arm]['sources']['outputs'])
    lines.append(f"{name}: {disagreement} pełnych poprawnych odpowiedzi mimo błędnego wyboru źródła przez osobną głowicę. Wskazuje to na niespójność generatora z selektorem w tych przypadkach; samego selektora nie można traktować jako nieomylnego audytora.")
lines+=['','Zmian względem wcześniejszych eksperymentów z zamrożonym H512 nie można przypisać wyłącznie odblokowaniu pamięci: tutaj zrestartowano również optymalizatory po kroku 20. Wewnętrzne porównanie fala/kontrola pozostaje dopasowane, ponieważ obie kopie miały ten sam restart.','','## Ograniczenia','','To jeden punkt startowy i jedno ziarno uczenia, mały wcześniej używany zestaw porównawczy 16 zadań źródłowych oraz 7 przykładów wcześniejszych zadań. Nie jest to dowód o całym modelu, całej pamięci ani o wszystkich możliwych falach. Okresy są liczone po tokenach, a nie w hercach fizycznego rezonatora.','','Działającego TSI nie podmieniono. Początkowy checkpoint pozostał niezmieniony. Hash pierwotnego artefaktu zachowano jako pochodzenie; aktualny stan pamięci ma osobny hash, aby nie sugerować, że wagi H512 pozostają oryginalne.','','Najlepsze wagi to `control.pt` i `wave.pt`. Pary `control-last.pt` / `control-optimizer.pt` oraz `wave-last.pt` / `wave-optimizer.pt` zapisano na ostatnim kroku. Przy dalszym wznawianiu należy użyć zgodnych kroków wag i optymalizatora oraz tego samego harmonogramu; nie łączyć najlepszego starszego checkpointu z nowszym stanem optymalizatora.']
(OUT/'WYNIKI.md').write_text('\n'.join(lines)+'\n',encoding='utf-8')
print(json.dumps({arm:{k:{a:b for a,b in value.items() if a!='outputs'} for k,value in row.items() if isinstance(value,dict)} for arm,row in r['results'].items()},ensure_ascii=False),flush=True)
