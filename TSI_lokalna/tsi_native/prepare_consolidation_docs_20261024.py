"""Current results in README, experiment detail in dated documentation and history."""
from pathlib import Path
import json,re
W=Path(__file__).resolve().parent;R=W/'consolidation-20261024-v1';P=W/'publish-readmes-20261023/AI-SI-TSI'
def read(p):return json.loads(p.read_text(encoding='utf-8'))
report=read(R/'report.json');q=read(R/'qualification.json');c=report['checks'][-1]
fresh=read(R/'fresh-time-latest_trained.json');audit=read(R/'exposure-audit.json');protocol=read(R/'protocol.json')
binary_audit=read(R/'binary-interference-audit.json')
assert binary_audit['coupling_disabled_as_in_direct_runtime']
assert fresh['checkpoint_sha256']==c['checkpoint_sha256'] and audit['actual']==dict(T=32,F=32,U=32)
marker='## 24 października 2026 — utrwalanie odczytu źródła'
section='\n\n'+marker+'\n\n'
section+='Wykonano osiem aktualizacji od ostatnich wytrenowanych wag. Utrzymano równą liczbę ekspozycji logicznych wraz z powtórkami: **T 32, F 32, U 32**. Uczenie uwagi na właściwy wynik ze źródła objęło również materiał ochronny. Zmniejszono tempo aktualizacji i powtarzano utracone fakty. Enkodery i cztery starsze warstwy dekodera pozostały zamrożone; trenowano osiem dodanych warstw.\n\n'
section+=f"Kontrola zapisanych i ponownie wczytanych wag: **{c['protected_correct']}/{c['protected_total']}** zachowanych odpowiedzi, **{c['original_109_correct']}/109** z pierwotnego zestawu, **{c['original_48_correct']}/48** podstawowych. Logika **{c['logic_correct']}/69**, znane godziny **{c['hours_correct']}/40**, nowe opisy czasu **{fresh['correct']}/16**.\n\n"
section+='Rozkład logiki: '+', '.join(f"**{s} {c['by_state'][s]['correct']}/{c['by_state'][s]['total']}**" for s in ('T','F','U'))+'.\n\n'
section+='Sprawdzono hipotezę o wymuszaniu dwóch stanów na aktywnej ścieżce: T/F/U mają osobne tokeny w obu tokenizerach, ich reprezentacje w obu enkoderach są różne, a dekoder wybiera z pełnego słownika. Niezależnie zweryfikowano 69 wyników tablic reguł. Nie stwierdzono twardej zamiany U na T/F w tych punktach. Błędne odpowiedzi dla oczekiwanego F: osiem T i cztery U; dla oczekiwanego U: jedno T.\n\n'
section+=('Przyjęto nowe wagi do dalszych badań po zachowaniu pełnego zestawu ochronnego. ' if q['accepted_changed'] else 'Zachowano nowe wagi do dalszych badań; przyjęty wcześniej zapis pozostaje bez zmian. ')
section+='**Nie osiągnął wymaganego poziomu.** Bez wdrożenia nowych wag do panelu, MUZ i walidatora. Trening internetowy pozostaje wyłączony.\n'
(W/'consolidation-history-section-20261024.md').write_text(section,encoding='utf-8')
history=P/'HISTORIA_TSI.md';t=history.read_text(encoding='utf-8');assert marker not in t
history.write_text(t.rstrip()+section+'\n',encoding='utf-8')
detail=P/'docs/UTRWALANIE_TSI_2026-10-24.md';assert not detail.exists()
detail.write_text('# Utrwalanie TSI — 24 października 2026\n'+section,encoding='utf-8')
data=dict(date='2026-10-24',updates=8,parameters=23018523,checks=report['checks'],qualification=q,
    protocol=protocol,exposure_audit=audit,binary_interference_audit=binary_audit,fresh_time_correct=fresh['correct'],fresh_time_total=16,
    application_deployed=False)
(P/'docs/UTRWALANIE_TSI_2026-10-24.json').write_text(json.dumps(data,ensure_ascii=False,indent=2),encoding='utf-8')
url='https://github.com/jbackk-lang/AI-SI-TSI/blob/main/docs/UTRWALANIE_TSI_2026-10-24.md'
status=f"Ostatnie utrwalanie: **8 aktualizacji wag — 24 października**. Wynik końcowy: **{c['protected_correct']}/{c['protected_total']}** zachowanych odpowiedzi, w tym **{c['original_109_correct']}/109** pierwotnych; logika **{c['logic_correct']}/69**, znane godziny **{c['hours_correct']}/40**, nowe opisy **{fresh['correct']}/16**. "
status+=('Nowy zapis przyjęto do dalszych badań. ' if q['accepted_changed'] else 'Przyjęty wcześniej zapis pozostaje bez zmian. ')
status+=f'[Raport utrwalania]({url}).'
p=P/'README.md';t=p.read_text(encoding='utf-8')
t=t.replace('**Stan: 23 października 2026.**','**Stan: 24 października 2026.**')
t=re.sub(r'Ostatnie utrwalanie obejmowało[^\n]*',status,t,count=1)
t=t.replace('[Najnowsza kontrola treningu i zapominania](https://github.com/jbackk-lang/AI-SI-TSI/blob/main/docs/TRENING_TSI_2026-10-23.md)',f'[Najnowsza kontrola treningu i zapominania]({url})')
if q['accepted_changed']:
    t=t.replace('**47/69**, wcześniej 38/69',f"**{c['logic_correct']}/69**")
    t=re.sub(r'Rozbicie wyniku według oczekiwanej wartości: .*?\. Rozpoznawanie',
        'Rozbicie wyniku według oczekiwanej wartości: '+', '.join(f"**{s} {c['by_state'][s]['correct']}/{c['by_state'][s]['total']}**" for s in ('T','F','U'))+'. Rozpoznawanie',t,count=1)
p.write_text(t,encoding='utf-8')
files=['README.md','HISTORIA_TSI.md','docs/UTRWALANIE_TSI_2026-10-24.md','docs/UTRWALANIE_TSI_2026-10-24.json']
for name in files:assert not re.search(r'(?i)(?:(?<![a-z0-9])[a-z]:[\\/]|file://|/Users/|/home/)',(P/name).read_text(encoding='utf-8'))
(W/'consolidation-publication-files-20261024.json').write_text(json.dumps(files),encoding='utf-8')
print(json.dumps(dict(files=files,private_paths=False)))
