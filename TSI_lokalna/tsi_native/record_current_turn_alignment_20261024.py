"""Publish measured results and promote only a protected, improving research model."""
from pathlib import Path
import hashlib,json,shutil
W=Path(__file__).resolve().parent
R=W/'language-foundation-20261024-v1/current-turn-alignment-1'
D=W/'publish-readmes-20261023/AI-SI-TSI'
def read(name):return json.loads((R/name).read_text(encoding='utf-8'))
result=read('generator-result.json');held=read('held-summary.json');fresh=read('fresh-three-turn-summary.json')
protected=read('protected56.json');updates=read('training-history.json')
weight_report=read('weight-update-'+Path(result['checkpoint']).stem+'.json')
assert weight_report['frozen_rules_unchanged']
assert all(weight_report[key]['changed_tensors']>0 for key in ('encoder_0','encoder_1','encoder_0_h512','encoder_1_h512'))
assert protected['total']==56 and all(r['causal_greedy_exact'] for r in protected['proof'])
assert held['after']['total']==fresh['after']['total']==8
checkpoint=R/result['checkpoint'];assert hashlib.sha256(checkpoint.read_bytes()).hexdigest()==result['sha256']
promote=(held['after']['dialogue_exact']>=held['before']['dialogue_exact'] and
    fresh['after']['final_exact']>=fresh['before']['final_exact'] and
    (held['after']['dialogue_exact']>held['before']['dialogue_exact'] or fresh['after']['final_exact']>fresh['before']['final_exact']))
registry_path=W/'MODEL_FOR_NEXT_TESTS.json';registry=json.loads(registry_path.read_text(encoding='utf-8'))
assert registry['latest_trained']['sha256']==result['parent_sha256']
shutil.copy2(registry_path,R/'model-registry-before.json')
if promote:
    registry['latest_trained']=dict(checkpoint=str(checkpoint.relative_to(W)),sha256=result['sha256'],
        purpose='Joint encoder and decoder current-instruction alignment on context-independent teaching dialogues',
        qualified_on_protected_48=True,qualified_on_extended_56=True,application_replacement_qualified=False,
        application_deployed=False,parameters=23542811,source_encoders_trained=True,decoder_trained=True,
        explicit_rule_matrices_frozen=True,previous_untested_benchmarks_not_carried_forward=True,
        protected_examples=str((R/'protected56.json').relative_to(W)),
        validation=dict(old_48_correct=48,old_48_total=48,new_core_correct=8,new_core_total=8,
            teaching_dialogues_correct=result['focus_exact'],teaching_dialogues_total=56,
            new_dialogues_correct=held['after']['dialogue_exact'],new_dialogues_total=8,
            fresh_three_turn_correct=fresh['after']['final_exact'],fresh_three_turn_total=8))
    registry_path.write_text(json.dumps(registry,ensure_ascii=False,indent=2),encoding='utf-8')
summary=dict(date='2026-10-24',attempted_updates=result['attempted_training_steps'],selected_step=result['steps'],
    protected_correct=56,protected_total=56,teaching_before=8,teaching_after=result['focus_exact'],teaching_total=56,
    two_turn=held,three_turn=fresh,rollbacks=sum(bool(r.get('rolled_back')) for r in updates['feedback']),
    research_model_promoted=promote,application_deployed=False,internet_training=False,
    method='Joint weight training, distillation from correct single-turn replies, and margin against previous assistant reply; no runtime answer lookup',
    scope='Known wording and context-independent instructions; three-turn sequences were fixed before training ended',
    both_encoders_and_h512_updated=True,frozen_rules_unchanged=True,
    model_parameters=23542811,checkpoint_MB=round(checkpoint.stat().st_size/1e6,3))
(R/'decision.json').write_text(json.dumps(summary,ensure_ascii=False,indent=2),encoding='utf-8')
name='docs/ODROZNIANIE_POLECENIA_OD_HISTORII_2026-10-24.md'
decision='Przyjęto zapis do dalszych badań; model aplikacji pozostał bez zmian.' if promote else 'Zachowano poprzedni model badawczy; wynik nie uzasadnia podmiany.'
doc=f'''# Bieżące polecenie i historia — 24 października 2026

**{decision}**

| Próba | Przed | Po |
|---|---:|---:|
| Chronione odpowiedzi | 56/56 | 56/56 |
| Uczone rozmowy | 8/56 | {result['focus_exact']}/56 |
| Odłożone kombinacje dwóch tur | {held['before']['dialogue_exact']}/8 | {held['after']['dialogue_exact']}/8 |
| Dodatkowe rozmowy trzech tur | {fresh['before']['final_exact']}/8 | {fresh['after']['final_exact']}/8 |

Pomiar przed treningiem: w 14 z 56 ćwiczonych kontekstów pierwszy token odpowiedzi odpowiadał poprzedniej odpowiedzi zamiast bieżącej. Poprawnie zaczynały się 23/56 odpowiedzi; w całości poprawnych było 8/56.

Wspólnie uczono oba enkodery, ich pamięci H512 i cały generator. Dla obsługiwanych, niezależnych od historii poleceń zestawiono odpowiedź z historią z poprawną odpowiedzią tej samej sieci bez historii. Dodatkowy składnik błędu rozróżniał bieżącą odpowiedź i odpowiedź z poprzedniej tury w pierwszym miejscu, gdzie ich tokeny się różniły. Nie dodano tabeli gotowych odpowiedzi w panelu ani wyszukiwania odpowiedzi podczas rozmowy.

Materiał podawano równomiernie według bieżących poleceń. Zachowano powtórki wcześniejszych odpowiedzi i zamrożenie sześciu macierzy reguł. Cofnięcie obejmowało oba enkodery, generator oraz stan optymalizatora; po cofnięciu zmniejszano krok uczenia. Liczba odrzuconych serii: **{summary['rollbacks']}**. Wykonano **{result['attempted_training_steps']}** głównych aktualizacji; wybrano zapis po **{result['steps']}**.

Osiem dodatkowych rozmów trzech tur ustalono przed zakończeniem treningu. Używają znanych sformułowań w nowych sekwencjach; nie sprawdzają nowego słownictwa. Historia zawiera rzeczywiste odpowiedzi modelu, również błędne; nie podmieniano ich na odpowiedzi nauczyciela. Obu prób końcowych nie używano do aktualizacji wag ani wyboru kroku wewnątrz tej rundy. Zestaw dwóch tur był już oceniany we wcześniejszych rundach, więc jest próbą porównawczą.

Model ma **23 542 811 parametrów**. Wybrany plik wag: **{summary['checkpoint_MB']:.2f} MB**, bez całego środowiska portable. Swobodna rozmowa nie osiągnęła wymaganego poziomu. Aplikacji, MUZ, walidatora i portable nie podmieniono. Internetowa pętla uczenia wag pozostaje wyłączona.
'''
(D/name).write_text(doc,encoding='utf-8')
(D/name.replace('.md','.json')).write_text(json.dumps(summary,ensure_ascii=False,indent=2),encoding='utf-8')
text=(D/'README.md').read_text(encoding='utf-8');marker='## Rozmowa z historią — najnowszy etap 24 października'
start=text.index(marker);end=text.index('## TIMDR —',start)
link='https://github.com/jbackk-lang/AI-SI-TSI/blob/main/'+name
section=marker+f'''

**Oba enkodery H512 i generator uczą się wspólnie.** Ostatnia runda: chronione odpowiedzi **56/56**, ćwiczone rozmowy **8/56 → {result['focus_exact']}/56**, porównawcze rozmowy dwóch tur **{held['before']['dialogue_exact']}/8 → {held['after']['dialogue_exact']}/8**, dodatkowe sekwencje trzech tur **{fresh['before']['final_exact']}/8 → {fresh['after']['final_exact']}/8**.

{decision} Swobodna rozmowa nie osiągnęła wymaganego poziomu. [Zakres prób i sposób treningu]({link}).

Model: **23 542 811 parametrów**, około **{summary['checkpoint_MB']:.2f} MB** wspólnych wag, bez całego portable. Automatyczna nauka wag z internetu pozostaje wyłączona.

'''
(D/'README.md').write_text(text[:start]+section+text[end:],encoding='utf-8')
history=(D/'HISTORIA_TSI.md').read_text(encoding='utf-8');heading='## 2026-10-24 — odróżnianie bieżącego polecenia od historii'
if heading not in history:
    history+=f'\n\n{heading}\n\nWspólny trening obu enkoderów i generatora z porównaniem poprawnej odpowiedzi bez historii i odpowiedzi z kontekstem. Chronione 56/56; uczone rozmowy {result["focus_exact"]}/56; porównawcze dwie tury {held["after"]["dialogue_exact"]}/8; dodatkowe trzy tury {fresh["after"]["final_exact"]}/8. {decision} [Raport]({link}).\n'
(D/'HISTORIA_TSI.md').write_text(history,encoding='utf-8')
names=['README.md','HISTORIA_TSI.md',name,name.replace('.md','.json')]
for filename in names:
    content=(D/filename).read_text(encoding='utf-8')
    assert 'C:/Users/' not in content and 'C:\\Users\\' not in content and 'file://' not in content
(W/'conversation-document-files.json').write_text(json.dumps(names,indent=2),encoding='utf-8')
print(json.dumps(summary,ensure_ascii=False))
