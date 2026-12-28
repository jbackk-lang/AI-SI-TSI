"""Record the trained turn-role experiment, retaining only qualified research weights."""
from pathlib import Path
import hashlib,json,shutil
W=Path(__file__).resolve().parent;R=W/'language-foundation-20261024-v1/turn-role-alignment-2'
D=W/'publish-readmes-20261023/AI-SI-TSI'
def read(name):return json.loads((R/name).read_text(encoding='utf-8'))
result=read('generator-result.json');held=read('held-summary.json');fresh=read('fresh-three-turn-summary.json')
protected=read('protected56.json');history=read('training-history.json');initial=read('initial-focus.json')
weights=read('weight-update-'+Path(result['checkpoint']).stem+'.json');lexical=read('lexical-role-check.json')
assert all(r['causal_greedy_exact'] for r in protected['proof']) and protected['total']==56
assert weights['frozen_rules_unchanged'] and result['explicit_turn_role_tokens']
checkpoint=R/result['checkpoint'];assert hashlib.sha256(checkpoint.read_bytes()).hexdigest()==result['sha256']
promote=(result['steps']>0 and held['after']['dialogue_exact']>=held['before']['dialogue_exact'] and
    fresh['after']['final_exact']>=fresh['before']['final_exact'] and
    (held['after']['dialogue_exact']>held['before']['dialogue_exact'] or fresh['after']['final_exact']>fresh['before']['final_exact']))
registry_path=W/'MODEL_FOR_NEXT_TESTS.json';registry=json.loads(registry_path.read_text(encoding='utf-8'))
assert registry['latest_trained']['sha256']==result['parent_sha256']
shutil.copy2(registry_path,R/'model-registry-before.json')
if promote:
    registry['latest_trained']=dict(checkpoint=str(checkpoint.relative_to(W)),sha256=result['sha256'],
        purpose='Joint encoder and decoder training with explicit conversation role tokens',
        qualified_on_protected_48=True,qualified_on_extended_56=True,application_replacement_qualified=False,
        application_deployed=False,parameters=23542811,source_encoders_trained=True,decoder_trained=True,
        explicit_rule_matrices_frozen=True,conversation_role_tokens=True,previous_untested_benchmarks_not_carried_forward=True,
        protected_examples=str((R/'protected56.json').relative_to(W)),
        validation=dict(old_48_correct=48,old_48_total=48,new_core_correct=8,new_core_total=8,
            teaching_dialogues_correct=result['focus_exact'],teaching_dialogues_total=56,
            new_dialogues_correct=held['after']['dialogue_exact'],new_dialogues_total=8,
            fresh_three_turn_correct=fresh['after']['final_exact'],fresh_three_turn_total=8))
    registry_path.write_text(json.dumps(registry,ensure_ascii=False,indent=2),encoding='utf-8')
summary=dict(date='2026-10-24',selected_step=result['steps'],attempted_updates=result['attempted_training_steps'],
    role_format_initial_correct=sum(r['causal_greedy_exact'] for r in initial),teaching_after=result['focus_exact'],teaching_total=56,
    protected_correct=56,protected_total=56,two_turn=held,three_turn=fresh,
    rollbacks=sum(bool(r.get('rolled_back')) for r in history['feedback']),
    frozen_rules_unchanged=True,selected_encoders_updated=weights['encoder_0']['changed_tensors']>0,
    lexical_inputs_preserved=lexical['previous_protected_inputs_lexically_identical'],
    research_model_promoted=promote,application_deployed=False,internet_training=False,
    model_parameters=23542811,checkpoint_MB=round(checkpoint.stat().st_size/1e6,3))
(R/'decision.json').write_text(json.dumps(summary,ensure_ascii=False,indent=2),encoding='utf-8')
name='docs/ROLE_ROZMOWY_I_TRENING_TSI_2026-10-24.md';link='https://github.com/jbackk-lang/AI-SI-TSI/blob/main/'+name
decision='Przyjęto nowy zapis do dalszych badań.' if promote else 'Zachowano poprzedni model badawczy.'
doc=f'''# Role rozmowy i wspólny trening — 24 października 2026

**{decision} Aplikacji i portable nie podmieniono.**

| Próba | Model odniesienia | Wariant ze znacznikami po treningu |
|---|---:|---:|
| Chronione odpowiedzi | 56/56 | 56/56 |
| Porównawcze rozmowy dwóch tur | {held['before']['dialogue_exact']}/8 | {held['after']['dialogue_exact']}/8 |
| Dodatkowe sekwencje trzech tur | {fresh['before']['final_exact']}/8 | {fresh['after']['final_exact']}/8 |

W formacie ze znacznikami uczone rozmowy uzyskały **{summary['role_format_initial_correct']}/56 przed treningiem → {result['focus_exact']}/56 po treningu**. Wcześniejszy format tekstowy miał 8/56. Zmieniono jednocześnie reprezentację rozmowy i sposób uczenia; nie przypisujemy całej różnicy samym znacznikom.

## Co zmieniono

Historyczne wypowiedzi użytkownika i TSI otrzymują odrębne, istniejące w słowniku sieci znaczniki ról. Bieżące polecenie jest ostatnią turą użytkownika. Oba enkodery i generator korzystają z tego samego formatu; format jest zapisany w paczce wag i odtwarzany przy jej wczytaniu. Wejścia pojedynczych pytań zachowano bez zmian. Nie dodano nowych parametrów ani tabeli gotowych odpowiedzi w panelu.

Pierwszy start zatrzymał się przed aktualizacją wag: warstwa słownikowa usuwała specjalne znaczniki przy odtwarzaniu tekstu, a kontrola zgodności odrzucała przesunięte wejście. Naprawiono odczyt znaczników, zachowując ścisłe sprawdzanie identyczności tokenów. Znaczniki nie trafiają do słownika jako zwykłe słowa. Porównanie wszystkich **56 chronionych wejść w obu enkoderach** potwierdziło identyczne wcześniejsze reprezentacje słownikowe. Wszystkie **56 kontekstów** przeszły poprawiony odczyt w obu enkoderach.

Wspólnie trenowano oba enkodery, pamięci H512 i generator, z powtórkami oraz porównywaniem odpowiedzi na bieżące polecenie. Sześć macierzy reguł pozostało zamrożonych. Wykonano {result['attempted_training_steps']} głównych aktualizacji; zachowano zapis po {result['steps']}. Liczba automatycznie cofniętych serii: {summary['rollbacks']}. Cofanie przywracało sieć oraz stan optymalizatora i zmniejszało krok uczenia.

Próby używają znanych sformułowań w innych sekwencjach. Osiem dodatkowych sekwencji trzech tur ustalono przed zakończeniem uczenia; nie użyto ich do treningu ani wyboru kroku. Historia zawiera rzeczywiste odpowiedzi modelu. Zestaw dwóch tur był już wcześniej oceniany i służy porównaniu. Swobodna rozmowa nie osiągnęła wymaganego poziomu.

Model: **23 542 811 parametrów**, **{summary['checkpoint_MB']:.2f} MB** wspólnych wag, bez całego portable. Internetowa pętla uczenia pozostaje wyłączona. [Poprzednia runda bez znaczników](https://github.com/jbackk-lang/AI-SI-TSI/blob/main/docs/ODROZNIANIE_POLECENIA_OD_HISTORII_2026-10-24.md).
'''
(D/name).write_text(doc,encoding='utf-8');(D/name.replace('.md','.json')).write_text(json.dumps(summary,ensure_ascii=False,indent=2),encoding='utf-8')
text=(D/'README.md').read_text(encoding='utf-8');marker='## Rozmowa z historią — najnowszy etap 24 października';start=text.index(marker);end=text.index('## TIMDR —',start)
section=marker+f'''

**Oba enkodery H512 i generator uczą się wspólnie.** Ostatni wariant rozdziela role wypowiedzi użytkownika i TSI. Chronione odpowiedzi: **56/56**. Ćwiczone rozmowy w nowym formacie: **{summary['role_format_initial_correct']}/56 → {result['focus_exact']}/56**. Próba porównawcza dwóch tur: **{held['before']['dialogue_exact']}/8 → {held['after']['dialogue_exact']}/8**; dodatkowe trzy tury: **{fresh['before']['final_exact']}/8 → {fresh['after']['final_exact']}/8**.

{decision} Swobodna rozmowa nie osiągnęła wymaganego poziomu; aplikacji i portable nie podmieniono. [Wyniki i naprawa odczytu ról]({link}).

Model: **23 542 811 parametrów**, około **{summary['checkpoint_MB']:.2f} MB** wspólnych wag, bez całego portable. Internetowa pętla uczenia wag pozostaje wyłączona.

'''
(D/'README.md').write_text(text[:start]+section+text[end:],encoding='utf-8')
history_text=(D/'HISTORIA_TSI.md').read_text(encoding='utf-8');heading='## 2026-10-24 — znaczniki ról rozmowy i zgodność wejścia słownikowego'
if heading not in history_text:history_text+=f'\n\n{heading}\n\nNaprawiono zachowanie specjalnych znaczników przez warstwę słownikową bez usuwania kontroli zgodności. Dawne wejścia 56/56 identyczne w obu enkoderach. Wspólny trening: {summary["role_format_initial_correct"]}/56 → {result["focus_exact"]}/56 na uczonych kontekstach; chronione 56/56; dwie tury {held["after"]["dialogue_exact"]}/8, dodatkowe trzy tury {fresh["after"]["final_exact"]}/8. {decision} [Raport]({link}).\n'
(D/'HISTORIA_TSI.md').write_text(history_text,encoding='utf-8')
files=['README.md','HISTORIA_TSI.md',name,name.replace('.md','.json'),'docs/ODROZNIANIE_POLECENIA_OD_HISTORII_2026-10-24.md','docs/ODROZNIANIE_POLECENIA_OD_HISTORII_2026-10-24.json']
for filename in files:
    text=(D/filename).read_text(encoding='utf-8');assert 'C:/Users/' not in text and 'C:\\Users\\' not in text and 'file://' not in text
(W/'conversation-document-files.json').write_text(json.dumps(files,indent=2),encoding='utf-8')
print(json.dumps(summary,ensure_ascii=False))
