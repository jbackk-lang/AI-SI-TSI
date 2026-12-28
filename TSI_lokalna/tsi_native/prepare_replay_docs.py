"""Summarize completed experiment without publishing weights or private paths."""
from pathlib import Path
import json,re
W=Path(__file__).resolve().parent;P=W/'publish-readmes-20261023/AI-SI-TSI';R=W/'chronological-replay-20261023-v1'
def read(p):return json.loads(p.read_text(encoding='utf-8'))
def write(p,v):p.write_text(json.dumps(v,ensure_ascii=False,indent=2),encoding='utf-8')
report=read(R/'report.json');qualification=read(R/'qualification.json');checks=report['checks']
size=read(W/'native-size-20261023.json');assert size['total_parameters']==23018523
fresh=read(R/'fresh-time-final.json');last=checks[-1]
marker='## 23 października 2026 — większy model i pięć etapów powtórek'
section='\n\n'+marker+'\n\n'
section+='Model rozszerzono z 14 853 139 do **23 018 523 parametrów**, a dekoder z 4 do **12 warstw**. Przy samym rozszerzeniu 98/98 wcześniejszych odpowiedzi i ich logity pozostały identyczne.\n\n'
section+='Następnie odtworzono pięć zapisanych programów nauczania w kolejności od najstarszego do najnowszego. Powtarzano poprawne etykiety, a nie wcześniejsze błędne wypowiedzi sieci. Oryginalne enkodery i cztery warstwy dekodera były zamrożone; uczyło się osiem dodanych warstw.\n\n'
section+='| Etap | Aktualizacje łącznie | Zachowane odpowiedzi | Logika ze źródłem |\n|---|---:|---:|---:|\n'
for c in checks:section+=f"| {c['stage']}/5 | {c['updates']} | {c['protected_correct']}/{c['protected_total']} | {c['logic_correct']}/69 |\n"
section+=f"\nKońcowa próba: znane opisy czasu **{last['hours_correct']}/40**, nowe opisy bez podpowiedzi **{fresh['correct']}/16**. Znany zestaw 40 przykładów był materiałem powtórek. Zestaw nowych opisów nie był materiałem treningu tego eksperymentu.\n\n"
section+=('Nie przyjęto nowych wag: zachowano zapis sprzed powtórek.\n' if qualification['parent_retained'] else f"Do dalszych badań przyjęto etap {qualification['selected_stage']}, który zachował chronione odpowiedzi.\n")
section+='\n**Nie osiągnął wymaganego poziomu.** Model badany nie został wdrożony do panelu, MUZ ani walidatora. Internetowy trening wag pozostaje wyłączony.\n'
(W/'replay-history-section.md').write_text(section,encoding='utf-8')
history=P/'HISTORIA_TSI.md';text=history.read_text(encoding='utf-8')
assert marker not in text,'Already prepared'
history.write_text(text.rstrip()+section+'\n',encoding='utf-8')
detail=P/'docs/POWTORKI_TSI_2026-10-23.md';detail.write_text('# Rozbudowa modelu i powtórki\n'+section,encoding='utf-8')
write(P/'docs/POWTORKI_TSI_2026-10-23.json',dict(date='2026-10-23',parameters=23018523,
    decoder_layers=12,stages_completed=report['stages_completed'],updates=report['updates'],checks=checks,
    final_fresh_time=dict(correct=fresh['correct'],total=16),qualification=qualification,
    old_weights_unchanged=True,training_internet=False,application_deployed=False))
write(P/'docs/POMIAR_TSI_2026-10-23.json',dict(model=size,application=read(W/'application-size-20261023.json')))
assessment=P/'docs/OCENA_TSI_2026-10-23.md'
old_assessment=assessment.read_text(encoding='utf-8')
summary='# Ocena TSI — aktualizacja 23 października 2026\n\n'
summary+=f"Model badany ma **23 018 523 parametry i 12 warstw dekodera**. Przy samym rozszerzeniu zachował 98/98 wcześniejszych odpowiedzi. Pięcioetapowe powtórki: końcowo **{last['protected_correct']}/{last['protected_total']}** chronionych odpowiedzi, **{last['logic_correct']}/69** logiki, **{last['hours_correct']}/40** znanych zadań o czasie i **{fresh['correct']}/16** nowych opisów.\n\n"
summary+=('Przyjętym punktem badań pozostaje rozszerzony zapis sprzed tej serii. ' if qualification['parent_retained'] else 'Przyjęty punkt badań wskazano w raporcie powtórek. ')
summary+='Panel, MUZ i walidator nie zostały podmienione. **Nie osiągnął wymaganego poziomu.**\n\n[Raport powtórek](https://github.com/jbackk-lang/AI-SI-TSI/blob/main/docs/POWTORKI_TSI_2026-10-23.md).\n\n---\n\n## Wcześniejsza ocena przed rozszerzeniem — zapis historyczny\n\n'
assessment.write_text(summary+old_assessment,encoding='utf-8')
readme=P/'README.md';text=readme.read_text(encoding='utf-8')
text=text.replace('Dekoder ma 4 warstwy','Dekoder ma 12 warstw')
for before,after in [('4 705 796','12 871 180'),('14 853 139','23 018 523'),('59,41 MB','92,07 MB'),('Zapis przyjętych wag razem ze stanem treningu','Zapis przyjętych wag bez stanu optymalizatora'),('162,82 MB',f"{size['checkpoint_MB']:.2f}".replace('.',',')+' MB')]:text=text.replace(before,after)
text=text.replace('Nowe opisy zmiany godziny: inne pary liczb i sformułowania, bez podpowiedzi','Opisy zmiany godziny ocenione przed obecną serią powtórek')
link='https://github.com/jbackk-lang/AI-SI-TSI/blob/main/docs/POWTORKI_TSI_2026-10-23.md'
note=f"Model powiększono bez zmiany wcześniejszych odpowiedzi. Ostatnia seria: **{report['stages_completed']}/5 etapów**, **{report['updates']} aktualizacji wag**; końcowo **{last['protected_correct']}/{last['protected_total']}** zachowanych odpowiedzi i **{last['logic_correct']}/69** w logice. "
note+=('Z powodu regresji zachowano wcześniejsze przyjęte wagi. ' if qualification['parent_retained'] else 'Wybór wag opisano w raporcie. ')
note+=f'[Wyniki powtórek i historia rozbudowy]({link}).\n\n'
text=text.replace('## Model i rozmiar\n\n','## Model i rozmiar\n\n'+note)
readme.write_text(text,encoding='utf-8')
files=['README.md','HISTORIA_TSI.md','docs/POWTORKI_TSI_2026-10-23.md','docs/POWTORKI_TSI_2026-10-23.json','docs/POMIAR_TSI_2026-10-23.json','docs/OCENA_TSI_2026-10-23.md']
for f in files:
    assert not re.search(r'(?i)(?:(?<![a-z0-9])[a-z]:[\\/]|file://|/Users/|/home/)',(P/f).read_text(encoding='utf-8'))
write(W/'replay-publication-files.json',files)
print(json.dumps(dict(files=files,private_paths=False)))
