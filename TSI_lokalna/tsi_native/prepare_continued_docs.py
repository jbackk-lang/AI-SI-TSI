"""Publish current continuation scores, preserving previous experiment history."""
from pathlib import Path
import json,re
W=Path(__file__).resolve().parent;R=W/'continued-rehearsal-20261023-v1';P=W/'publish-readmes-20261023/AI-SI-TSI'
def read(p):return json.loads(p.read_text(encoding='utf-8'))
report=read(R/'report.json');q=read(R/'qualification.json');checks=report['checks'];last=checks[-1]
fresh=read(R/'fresh-time-latest_trained.json');assert fresh['checkpoint_sha256']==last['checkpoint_sha256']
marker='## 23 października 2026 — dalsze utrwalanie po pięciu etapach'
section='\n\n'+marker+'\n\n'
section+='Trening kontynuowano z ostatnich wytrenowanych wag, z mniejszym tempem aktualizacji. Co krok powracano do utraconych odpowiedzi, a zestaw ochronny rozszerzono ze 109 do **117**: dodano osiem nowych poprawnych przypadków. Starsze parametry pozostały zamrożone; uczyły się dodane warstwy.\n\n'
section+='| Aktualizacje | Zachowane ze 117 | Zachowane z pierwotnych 109 | Logika | Znane godziny |\n|---|---:|---:|---:|---:|\n'
for c in checks:section+=f"| {c['step']} | {c['protected_correct']}/117 | {c['original_109_correct']}/109 | {c['logic_correct']}/69 | {c['hours_correct']}/40 |\n"
section+=f"\nNowe opisy czasu, nieużywane w treningu tej serii: **{fresh['correct']}/16**. Wynik końcowy T/F/U: "+', '.join(f"**{s} {last['by_state'][s]['correct']}/{last['by_state'][s]['total']}**" for s in ('T','F','U'))+'.\n\n'
section+=(f"Do dalszych badań przyjęto zapis po {q['selected_step']} aktualizacjach, który zachował cały zestaw ochronny. " if q['accepted_changed'] else 'Zachowano wcześniejszy przyjęty zapis; kolejne wytrenowane wagi pozostają materiałem do dalszych badań. ')
section+='Panel, MUZ i walidator nie zostały podmienione. Internetowy trening wag pozostaje wyłączony. **Nie osiągnął wymaganego poziomu.**\n'
(W/'continued-history-section.md').write_text(section,encoding='utf-8')
for name in ('HISTORIA_TSI.md','docs/POWTORKI_TSI_2026-10-23.md'):
    p=P/name;t=p.read_text(encoding='utf-8');assert marker not in t
    p.write_text(t.rstrip()+section+'\n',encoding='utf-8')
p=P/'docs/POWTORKI_TSI_2026-10-23.json';data=read(p)
data['continued_rehearsal']=dict(updates=report['updates'],checks=checks,qualification=q,
    protected_union=117,fresh_time_correct=fresh['correct'],fresh_time_total=16)
p.write_text(json.dumps(data,ensure_ascii=False,indent=2),encoding='utf-8')
status=f"Ostatnia seria utrwalania: **{report['updates']} aktualizacji wag**, **{last['protected_correct']}/117** zachowanych odpowiedzi, **{last['logic_correct']}/69** w logice i **{last['hours_correct']}/40** znanych zadań o czasie. Nowe opisy czasu: **{fresh['correct']}/16**. "
status+=('Wcześniejszy przyjęty zapis pozostaje podstawą dalszych badań. ' if not q['accepted_changed'] else f"Do dalszych badań wybrano zapis po {q['selected_step']} aktualizacjach. ")
status+='[Szczegóły powtórek](https://github.com/jbackk-lang/AI-SI-TSI/blob/main/docs/POWTORKI_TSI_2026-10-23.md).'
p=P/'README.md';t=p.read_text(encoding='utf-8')
t=re.sub(r'Model powiększono bez zmiany wcześniejszych odpowiedzi\.[^\n]*',status,t,count=1)
if q['accepted_changed']:
    selected=next(c for c in checks if c['step']==q['selected_step'])
    t=t.replace('**47/69**, wcześniej 38/69',f"**{selected['logic_correct']}/69**")
    t=re.sub(r'Rozbicie wyniku według oczekiwanej wartości: .*?\. Rozpoznawanie',
        'Rozbicie wyniku według oczekiwanej wartości: '+', '.join(f"**{s} {selected['by_state'][s]['correct']}/{selected['by_state'][s]['total']}**" for s in ('T','F','U'))+'. Rozpoznawanie',t,count=1)
p.write_text(t,encoding='utf-8')
p=P/'docs/OCENA_TSI_2026-10-23.md';t=p.read_text(encoding='utf-8')
p.write_text('# Najnowsze utrwalanie TSI — 23 października 2026\n\n'+status+'\n\n**Nie osiągnął wymaganego poziomu.**\n\n---\n\n'+t,encoding='utf-8')
files=['README.md','HISTORIA_TSI.md','docs/POWTORKI_TSI_2026-10-23.md','docs/POWTORKI_TSI_2026-10-23.json','docs/OCENA_TSI_2026-10-23.md']
for name in files:assert not re.search(r'(?i)(?:(?<![a-z0-9])[a-z]:[\\/]|file://|/Users/|/home/)',(P/name).read_text(encoding='utf-8'))
(W/'continued-publication-files.json').write_text(json.dumps(files),encoding='utf-8')
print(json.dumps(dict(files=files,private_paths=False)))
