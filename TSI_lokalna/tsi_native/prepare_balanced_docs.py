"""Add the balanced replay outcome to the current documentation."""
from pathlib import Path
import json,re
W=Path(__file__).resolve().parent;R=W/'balanced-continuation-20261023-v1';P=W/'publish-readmes-20261023/AI-SI-TSI'
def read(p):return json.loads(p.read_text(encoding='utf-8'))
report=read(R/'report.json');q=read(R/'qualification.json');c=report['checks'][-1]
fresh=read(R/'fresh-time-latest_trained.json');audit=read(R/'exposure-audit.json')
assert fresh['checkpoint_sha256']==c['checkpoint_sha256']
assert audit['actual']==dict(T=32,F=32,U=32)
marker='## 23 października 2026 — równy udział stanów w całych powtórkach'
section='\n\n'+marker+'\n\n'
section+='Audyt poprzedniej serii wykazał nierówny udział stanów po dodaniu materiału ochronnego: **T 46, F 22, U 65** ekspozycji logicznych. Wyrównano cały dobór przykładów, łącznie z powtórkami. Kolejne osiem aktualizacji zawierało dokładnie **T 32, F 32, U 32** ekspozycje. Liczby potwierdzono z faktycznie użytych partii.\n\n'
section+=f"Po dodatkowym treningu: **{c['protected_correct']}/{c['protected_total']}** zachowanych odpowiedzi, w tym **{c['original_109_correct']}/109** z pierwotnego zestawu i **{c['original_48_correct']}/48** podstawowych. Logika **{c['logic_correct']}/69**; "+', '.join(f"{s} **{c['by_state'][s]['correct']}/{c['by_state'][s]['total']}**" for s in ('T','F','U'))+f". Znane godziny **{c['hours_correct']}/40**, nowe opisy **{fresh['correct']}/16**.\n\n"
section+=('Do dalszych badań przyjęto nowe wagi po zachowaniu pełnego zestawu ochronnego. ' if q['accepted_changed'] else 'Najnowszy zapis zachowano do dalszych badań, bez zastąpienia wcześniejszych przyjętych wag. ')
section+='**Nie osiągnął wymaganego poziomu.** Bez podmiany panelu, MUZ i walidatora.\n'
(W/'balanced-history-section.md').write_text((W/'continued-history-section.md').read_text(encoding='utf-8')+section,encoding='utf-8')
for name in ('HISTORIA_TSI.md','docs/POWTORKI_TSI_2026-10-23.md'):
    p=P/name;t=p.read_text(encoding='utf-8');assert marker not in t
    p.write_text(t.rstrip()+section+'\n',encoding='utf-8')
p=P/'docs/POWTORKI_TSI_2026-10-23.json';data=read(p)
data['balanced_continuation']=dict(updates=8,checks=report['checks'],qualification=q,
    exposure_audit=audit,fresh_time_correct=fresh['correct'],fresh_time_total=16)
p.write_text(json.dumps(data,ensure_ascii=False,indent=2),encoding='utf-8')
status=f"Ostatnie utrwalanie obejmowało **16 + 8 aktualizacji wag**. W końcowej serii wyrównano udział T/F/U wraz z powtórkami. Wynik końcowy: **{c['protected_correct']}/{c['protected_total']}** zachowanych odpowiedzi, **{c['logic_correct']}/69** w logice i **{c['hours_correct']}/40** znanych zadań o czasie; nowe opisy **{fresh['correct']}/16**. "
status+=('Do dalszych badań przyjęto nowe wagi. ' if q['accepted_changed'] else 'Wcześniejszy przyjęty zapis pozostaje podstawą dalszych badań. ')
status+='[Szczegóły powtórek](https://github.com/jbackk-lang/AI-SI-TSI/blob/main/docs/POWTORKI_TSI_2026-10-23.md).'
p=P/'README.md';t=p.read_text(encoding='utf-8')
t=re.sub(r'Ostatnia seria utrwalania:[^\n]*',status,t,count=1)
if q['accepted_changed']:
    t=t.replace('**47/69**, wcześniej 38/69',f"**{c['logic_correct']}/69**")
    t=re.sub(r'Rozbicie wyniku według oczekiwanej wartości: .*?\. Rozpoznawanie',
        'Rozbicie wyniku według oczekiwanej wartości: '+', '.join(f"**{s} {c['by_state'][s]['correct']}/{c['by_state'][s]['total']}**" for s in ('T','F','U'))+'. Rozpoznawanie',t,count=1)
p.write_text(t,encoding='utf-8')
p=P/'docs/OCENA_TSI_2026-10-23.md';t=p.read_text(encoding='utf-8')
p.write_text('# Aktualna kontrola po wyrównaniu powtórek\n\n'+status+'\n\n**Nie osiągnął wymaganego poziomu.**\n\n---\n\n'+t,encoding='utf-8')
files=['README.md','HISTORIA_TSI.md','docs/POWTORKI_TSI_2026-10-23.md','docs/POWTORKI_TSI_2026-10-23.json','docs/OCENA_TSI_2026-10-23.md']
for name in files:assert not re.search(r'(?i)(?:(?<![a-z0-9])[a-z]:[\\/]|file://|/Users/|/home/)',(P/name).read_text(encoding='utf-8'))
(W/'balanced-publication-files.json').write_text(json.dumps(files),encoding='utf-8')
print(json.dumps(dict(files=files,private_paths=False)))
