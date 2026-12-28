"""Documentation-only account of completed trials and the unchanged safe model."""
from pathlib import Path
import json,re
W=Path(__file__).resolve().parent; P=W/'publish-readmes-20261023/AI-SI-TSI'
def load(p):return json.loads(p.read_text(encoding='utf-8'))
reg=load(W/'MODEL_FOR_NEXT_TESTS.json')
assert reg['accepted']['sha256']=='abf9fdcfca34e146372a1afc567bf08e3628e8a94e173e462db2689ef07400c7','Prepare updated accepted-state documentation instead'
names=('native-state-repair-20261023-v1','native-state-repair-balanced-20261023-v2')
runs=[load(W/n/'report.json') for n in names]
assert all(not c['accepted'] for r in runs for c in r['checks'])
fresh=[load(W/names[1]/f'fresh-time-{which}.json') for which in ('parent','trained')]
audit=load(W/names[0]/'exposure-audit.json')
protocol=load(W/names[1]/'protocol.json')
marker='## 23 października 2026 — korekta klas i odczytu wyniku ze źródła'
rows=[]
for label,report in zip(('Próba 1','Próba 2: wyrównanie i uwaga'),runs):
    for c in sorted(report['checks'],key=lambda x:x['step']):
        s=c['by_state']
        rows.append(f"| {label}, krok {c['step']} | {c['protected_correct']}/98 | {c['logic_correct']}/69 | {s['T']['correct']}/23 | {s['F']['correct']}/19 | {s['U']['correct']}/27 | Odrzucony |")
table='\n'.join(rows)
section=f'''\n\n{marker}

Wykonano 16 aktualizacji pierwszej próby oraz 8 aktualizacji drugiej. Uczono oba enkodery i dekoder; reguły formalne pozostały zamrożone. Oceniano ponownie wczytane wagi i pełne odpowiedzi sieci, bez podmiany wyniku przez nauczyciela.

| Zapis | Zachowane wcześniejsze odpowiedzi | Tablica źródłowa | T | F | U | Decyzja |
|---|---:|---:|---:|---:|---:|---|
{table}

Chronione 98 przykładów obejmuje 48 wcześniejszych odpowiedzi o faktach i języku, 47 poprawnych wyników logiki oraz 3 poprawne opisy czasu. Podwyższenie łącznego wyniku nie wystarcza do przyjęcia zapisu, jeżeli stracił wcześniej poprawne odpowiedzi.

Audyt pierwszej próby wykazał, że po doliczeniu powtórek udział celów wynosił **T 53, F 32, U 58**, mimo równej liczby nowych ćwiczeń. Druga próba wyrównuje łączny nadzorowany błąd klas: liczby przykładów to T {protocol['actual_gate_exposure']['T']}, F {protocol['actual_gate_exposure']['F']}, U {protocol['actual_gate_exposure']['U']}, a wagi błędu dają każdej klasie taki sam łączny udział. Dodatkowo uwagę sieci uczono kierować na fragment „Wynik reguły”, zamiast na same operandy. Tablica jest materiałem źródłowym dla enkoderów; nie zastępuje wyjścia dekodera.

Pierwsza próba pokazała konkretny błąd: odpowiedź F dla `F NOR F`, chociaż źródło podawało T. Poprawa klasy F kosztem poprawnych odpowiedzi T została rozpoznana jako regresja.

Dodatkowy sprawdzian 16 nowych opisów czasu, z innymi pytaniami i liczbami, dał **{fresh[0]['correct']}/16** dla bezpiecznych wag oraz **{fresh[1]['correct']}/16** dla drugiej próby. Te sformułowania nie weszły do treningu. Oddzielnie przygotowano program 72 przykładów czasowych; w tym etapie go nie trenowano. Starszy test 3/16 i nowy sprawdzian stanowią odrębne zbiory. Trzy poprawne przykłady starszego zestawu weszły do chronionych powtórek nowych prób.

**Stan przyjęty pozostaje bez zmian:** 48/48 wcześniejszych odpowiedzi, odczyt źródła logicznego 47/69 (T 21/23, F 0/19, U 26/27), starsze parafrazy czasu 3/16. Nowe próby odrzucono. Panel, MUZ, walidator i paczki portable nie otrzymały tych wag. Nauka internetowa pozostaje zatrzymana.
'''
history=P/'HISTORIA_TSI.md';old=history.read_text(encoding='utf-8-sig')
assert marker not in old
history.write_text(old.rstrip()+section+'\n',encoding='utf-8')
(W/'state-repair-history-section.md').write_text(section,encoding='utf-8')
doc='# Korekta odczytu źródła i kontrola zapominania — 23 października 2026\n'+section
(P/'docs/TRENING_TSI_2026-10-23.md').write_text(doc,encoding='utf-8')
summary=dict(date='2026-10-23',accepted_checkpoint_sha256=reg['accepted']['sha256'],
 accepted_model_unchanged=True,experiments=[dict(name=n,checks=r['checks']) for n,r in zip(names,runs)],
 first_exposure=audit,second_exposure=protocol['actual_gate_exposure'],second_class_weights=protocol['supervised_class_weights'],
 fresh_time=dict(parent_correct=fresh[0]['correct'],trained_correct=fresh[1]['correct'],total=16,
  story_and_question_templates_absent_from_training=True),
 protected=dict(facts_and_language=48,logic=47,older_time=3,total=98),
 reference_in_encoders_only=True,output_substituted=False,deployed=False,internet_learning_stopped=True,
 temporal_curriculum=dict(prepared=72,trained=0,held_out=16))
(P/'docs/TRENING_TSI_2026-10-23.json').write_text(json.dumps(summary,ensure_ascii=False,indent=2),encoding='utf-8')
readme=P/'README.md';text=readme.read_text(encoding='utf-8-sig')
needle='| Nowe opisy zmiany godziny: inne pary liczb i sformułowania, bez podpowiedzi | **3/16** |'
assert text.count(needle)==1
text=text.replace(needle,needle+f"\n| Dodatkowy zestaw nowych opisów i pytań o czas, bez treningu na tych sformułowaniach | **{fresh[0]['correct']}/16** |")
needle='[Zakres oceny i decyzja o wagach]'
assert text.count(needle)==1
text=text.replace(needle,'[Najnowsza kontrola treningu i zapominania](https://github.com/jbackk-lang/AI-SI-TSI/blob/main/docs/TRENING_TSI_2026-10-23.md). '+needle)
readme.write_text(text,encoding='utf-8')
files=['README.md','HISTORIA_TSI.md','docs/TRENING_TSI_2026-10-23.md','docs/TRENING_TSI_2026-10-23.json']
for name in files:
    text=(P/name).read_text(encoding='utf-8')
    assert not re.search(r'(?i)(?:(?<![a-z0-9])[a-z]:[\\/]|file://|/Users/|/home/)',text)
    assert not name.endswith(('.py','.pt','.bin','.safetensors'))
(W/'state-repair-publication-files.json').write_text(json.dumps(files),encoding='utf-8')
print(json.dumps(summary,ensure_ascii=False))
