from pathlib import Path
import json
W=Path(__file__).resolve().parent;R=W/'source-readout-rehearsal-20261025';D=W/'publish-readmes-20261023/AI-SI-TSI'
r=json.loads((R/'result.json').read_text());accepted=r['qualifies_without_repeated_control_regression']
lines=['# Dalszy trening odczytu TSI — 25 października 2026','',
'## Zakres','',
'Kontynuowano od ostatnich zapisanych wag. Trening objął 148 przykładów: 48 bez podawania treści źródła, 36 powtórek starszego interfejsu i 64 dodatkowe przykłady z podanym źródłem. Dodano różne imiona, dwa przedmioty, dwa kolory oraz dwa sposoby zadawania pytania. Kontrolnych pytań i imion nie dopisano do treningu.', '',
'Uczono wyłącznie istniejącą warstwę odczytu statusów F/U. Enkodery, pozostały generator i macierze reguł zachowano. Dotychczasowy tor potwierdzonego T i odpowiedzi bez statusu omija uczoną warstwę i pozostał identyczny. W tym etapie nie trenowano swobodnej rozmowy ani odpowiedzi wymagających podania nowego faktu.', '',
'## Pełne, samodzielne odpowiedzi','',
'| Sprawdzian | Przed | Po |','|---|---:|---:|',
f"| Kontrole bez treści źródła | 15/15 | {r['withheld_control_exact']}/{r['withheld_control_total']} |",
f"| Starszy interfejs z podanym źródłem | {r['legacy_source_before']}/4 | {r['legacy_source_exact']}/{r['legacy_source_total']} |",
f"| Nowe źródła dla Alicji i Roberta | — | {r['fresh_source_exact']}/{r['fresh_source_total']} |", '',
f"Przy podawaniu prawidłowego początku odpowiedzi: {r['teacher_prefix_before']}/{r['teacher_prefix_total']} → {r['teacher_prefix_after']}/{r['teacher_prefix_total']}. Wynik tego ćwiczenia nie jest wynikiem samodzielnej rozmowy.", '',
f"Kandydat {'zachowany do dalszych badań' if accepted else 'nieprzyjęty z powodu regresji kontroli; poprzednie wagi zachowane'}. Rozmiar: **{r['parameters']:,} parametrów**, **{r['checkpoint_MB']:.3f} MB** pliku wag. Wyniki nie obejmują ponownego sprawdzenia całego przepływu pamięci, którego ostatni wynik pozostaje 4/8. Panel, MUZ, walidator i portable zachowują dotychczasowe wagi.", '',
'## Odpowiedzi starszego interfejsu','', '| Próba | Status | Odpowiedź |', '|---|---|---|']
for row in r['legacy_source_answers']:lines.append(f"| {row['case']} | {row['status']} | {row['answer']} |")
lines+=['','## Nowe źródła','','| Próba | Status | Odpowiedź |','|---|---|---|']
for row in r['fresh_source_answers']:lines.append(f"| {row['case']} | {row['status']} | {row['answer']} |")
lines+=['','## Kontrola wcześniejszych odpowiedzi','','| Imię | Status wartości / pozostałych ról | Odpowiedź |','|---|---|---|']
for row in r['actual']:lines.append(f"| {row['name']} | {row['status']} / {row['other_roles']} | {row['answer']} |")
lines+=['','Swobodna rozmowa nie osiągnęła wymaganego poziomu. Następnym zadaniem pozostaje poprawa odpowiedzi o konkretnych osobach i faktach, oddzielnie od odczytu statusu F/U.','']
(D/'docs/TRENING_ODCZYTU_TSI_2026-10-25.md').write_text('\n'.join(lines),encoding='utf-8')
p=D/'README.md';text=p.read_text(encoding='utf-8');text=text.replace('**Stan: 24 października 2026.**','**Stan: 25 października 2026.**')
addition=f"## Ostatni trening — 25 października\n\nOdczyt F/U przy podanym źródle: **1/4 → {r['legacy_source_exact']}/4**; nowe źródła: **{r['fresh_source_exact']}/{r['fresh_source_total']}**. Wcześniejsze kontrole bez treści źródła: **15/15 → {r['withheld_control_exact']}/15**. Trenowano warstwę odczytu na 148 przykładach z powtórkami. Nowe wagi pozostają badawcze; aplikacji i portable nie podmieniono. [Pełne wyniki i odpowiedzi](docs/TRENING_ODCZYTU_TSI_2026-10-25.md).\n\n"
assert '## Ostatni trening — 25 października' not in text;text=text.replace('## Model i rozmiar',addition+'## Model i rozmiar');p.write_text(text,encoding='utf-8')
p=D/'HISTORIA_TSI.md';p.write_text(p.read_text(encoding='utf-8')+f"\n\n## 25 października — powtórki i źródła\n\nTrening odczytu F/U na 148 przykładach. Starszy interfejs: 1/4 → {r['legacy_source_exact']}/4, nowe źródła {r['fresh_source_exact']}/8, wcześniejsze kontrole 15/15 → {r['withheld_control_exact']}/15. [Wyniki i odpowiedzi](docs/TRENING_ODCZYTU_TSI_2026-10-25.md). Działające aplikacje pozostały bez zmian.\n",encoding='utf-8')
if accepted:
 manifest=dict(checkpoint='../source-readout-rehearsal-20261025/candidate.pt',workspace_relative_checkpoint='source-readout-rehearsal-20261025/candidate.pt',sha256=r['sha256'],format='tsi_ternary_readout_direct_v1',latest_round_accepted_for_further_research=True,withheld_control_exact=r['withheld_control_exact'],source_present_compatibility=r['legacy_source_exact'],fresh_source_exact=r['fresh_source_exact'],production_changed=False)
 (W/'hybrid-memory-20261024/RESEARCH_CANDIDATE.json').write_text(json.dumps(manifest,indent=2),encoding='utf-8')
print(json.dumps(dict(accepted=accepted,withheld=r['withheld_control_exact'],legacy=r['legacy_source_exact'],fresh=r['fresh_source_exact']),ensure_ascii=False))
