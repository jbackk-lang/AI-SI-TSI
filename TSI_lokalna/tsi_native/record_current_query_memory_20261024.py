"""Record the successful isolated query/context flow with exact provenance."""
from pathlib import Path
import hashlib,json,re,shutil,torch
W=Path(__file__).resolve().parent;root=W/'language-foundation-20261024-v1';R=root/'current-query-memory-1'
D=W/'publish-readmes-20261023/AI-SI-TSI'
def read(name):return json.loads((R/name).read_text(encoding='utf-8'))
record=read('generator-result.json');held=read('held-summary.json');fresh=read('fresh-three-turn-summary.json');protected=read('protected56.json')
assert held['after']['dialogue_exact']==8 and fresh['after']['final_exact']==8
assert protected['total']==56 and all(r['causal_greedy_exact'] for r in protected['proof'])
parent_record=json.loads((root/'joint-context-1/generator-result.json').read_text(encoding='utf-8'))
candidate=torch.load(R/record['checkpoint'],weights_only=True,map_location='cpu')
parent=torch.load(root/'joint-context-1'/parent_record['checkpoint'],weights_only=True,map_location='cpu')
assert record['parent_sha256']==parent_record['sha256']
for before,after in ((parent['generator_weights'],candidate['generator_weights']),
                     (parent['encoder_checkpoint']['weights'],candidate['encoder_checkpoint']['weights'])):
    assert before.keys()==after.keys() and all(torch.equal(before[key],after[key]) for key in before)
assert candidate['conversation_current_query'] and not candidate['conversation_role_tokens']
rows=read('held-dialogues.json')['rows']
for row in rows:
    if row['model']=='after':
        generation=row['response']['unified_conversation']['generation']
        assert generation['separate_decoder_query']
        assert generation['encoder_memory_tokens']>generation['termination']['prefix_tokens']
summary=dict(date='2026-10-24',protected_correct=56,protected_total=56,two_turn=held,three_turn=fresh,
    method='Full conversation to both encoders; current instruction and retained explicit facts to the decoder; no output lookup',
    weights_changed=False,optimizer_updates=0,history_retained_in_encoder_memory=True,
    default_application_changed=False,internet_training=False,
    scope='Comparative known context-independent instructions, including actual model replies in three-turn histories',
    model_parameters=23542811,checkpoint_MB=round((R/record['checkpoint']).stat().st_size/1e6,3))
(R/'decision.json').write_text(json.dumps(summary,ensure_ascii=False,indent=2),encoding='utf-8')
registry_path=W/'MODEL_FOR_NEXT_TESTS.json';registry=json.loads(registry_path.read_text(encoding='utf-8'))
shutil.copy2(registry_path,R/'model-registry-before.json')
registry['latest_conversation_candidate']=dict(checkpoint=str((R/record['checkpoint']).relative_to(W)),sha256=record['sha256'],
    parent_weights_sha256=record['parent_sha256'],weights_changed=False,conversation_current_query=True,
    application_replacement_qualified=False,application_deployed=False,
    protected_correct=56,protected_total=56,comparative_two_turn_correct=8,comparative_two_turn_total=8,
    comparative_three_turn_correct=8,comparative_three_turn_total=8)
registry_path.write_text(json.dumps(registry,ensure_ascii=False,indent=2),encoding='utf-8')
name='docs/BIEZACE_POLECENIE_I_PAMIEC_TSI_2026-10-24.md';link='https://github.com/jbackk-lang/AI-SI-TSI/blob/main/'+name
doc=f'''# Bieżące polecenie i pamięć — 24 października 2026

**Rozdzielenie wejść generatora i enkoderów poprawiło porównawcze rozmowy.** Wariant jest zapisany i uruchamiany lokalnie do dalszych badań. Domyślnego panelu, MUZ, walidatora i portable nie podmieniono.

| Próba | Poprzedni przepływ | Rozdzielone wejścia |
|---|---:|---:|
| Chronione odpowiedzi | 56/56 | 56/56 |
| Porównawcze rozmowy dwóch tur | {held['before']['dialogue_exact']}/8 | 8/8 |
| Porównawcze sekwencje trzech tur | {fresh['before']['final_exact']}/8 | 8/8 |

## Jak działa wariant

Oba enkodery nadal otrzymują pełną zachowaną historię razem z bieżącą wiadomością. Generator otrzymuje osobno bieżące polecenie oraz zachowane jawne fakty, a do historii sięga przez uwagę do reprezentacji enkoderów. Nie dokleja całej wcześniejszej rozmowy do własnego prefiksu generowania. Specjalistyczna ścieżka sprawdzania przez macierze TIMDR pozostaje dotychczasowa.

Wagi obu enkoderów i generatora są **dokładnie identyczne** z wcześniejszym wybranym modelem. Nie wykonano tu aktualizacji optymalizatora; poprawa pochodzi ze zmiany przepływu wejść. Nie dodano wyszukiwania gotowej odpowiedzi, nowych aliasów poleceń ani tekstowych zastępników wyniku sieci.

Przykładowa rzeczywista sekwencja:

- „Dzień dobry.” → „Dzień dobry! W czym mogę pomóc?”
- „Napisz jedno zdanie o lesie.” → „W lesie rosną drzewa.”
- „Cześć!” → „Cześć! O czym chcesz porozmawiać?”

Każda kolejna odpowiedź korzystała z rzeczywistych wcześniejszych wypowiedzi tej samej sieci. Kontrola potwierdziła zachowanie historii bez odcinania tur. Porównanie z dodatkowym wariantem, w którym jeden enkoder otrzymywał tylko bieżące polecenie, również dało 8/8 w próbie dwóch tur; wybrano prostszy wariant z pełną historią w obu enkoderach.

## Zakres i dalsza praca

To znane, niezależne od historii polecenia w różnych sekwencjach. Zestawy były wcześniej oceniane; wyniki są porównawcze. Następny etap obejmuje pytania wymagające informacji z wcześniejszych tur oraz nowe sformułowania. Swobodna rozmowa nie osiągnęła wymaganego poziomu.

Dwie poprzedzające rundy wspólnego treningu nie poprawiły odłożonych rozmów: [porównywanie bieżącej i poprzedniej odpowiedzi](https://github.com/jbackk-lang/AI-SI-TSI/blob/main/docs/ODROZNIANIE_POLECENIA_OD_HISTORII_2026-10-24.md) oraz [znaczniki ról i poprawka warstwy słownikowej](https://github.com/jbackk-lang/AI-SI-TSI/blob/main/docs/ROLE_ROZMOWY_I_TRENING_TSI_2026-10-24.md). Ich wag nie przyjęto. Zmiana przepływu korzysta z zachowanych wcześniejszych wag.

Model: **23 542 811 parametrów**, **{summary['checkpoint_MB']:.2f} MB** wspólnych wag, bez całego portable. Sześć macierzy reguł zachowano. Internetowa pętla uczenia wag pozostaje wyłączona.
'''
(D/name).write_text(doc,encoding='utf-8');(D/name.replace('.md','.json')).write_text(json.dumps(summary,ensure_ascii=False,indent=2),encoding='utf-8')
text=(D/'README.md').read_text(encoding='utf-8');marker='## Rozmowa z historią — najnowszy etap 24 października';start=text.index(marker);end=text.index('## TIMDR —',start)
section=marker+f'''

**Poprawiono przepływ bieżącego polecenia i historii.** W zapisanym wariancie badawczym generator otrzymuje osobno bieżące polecenie, a oba enkodery nadal otrzymują pełną historię. Chronione odpowiedzi: **56/56**. Porównawcze rozmowy dwóch tur: **{held['before']['dialogue_exact']}/8 → 8/8**; sekwencje trzech tur: **{fresh['before']['final_exact']}/8 → 8/8**.

Wykorzystano wcześniejsze wagi bez zmiany parametrów. Próby dotyczą znanych poleceń w innych sekwencjach. Dalsza praca: pytania wymagające wcześniejszych informacji i nowe sformułowania. Swobodna rozmowa nie osiągnęła wymaganego poziomu. Domyślnego panelu i portable nie podmieniono. [Przepływ i rzeczywisty przykład rozmowy]({link}).

Model: **23 542 811 parametrów**, około **{summary['checkpoint_MB']:.2f} MB** wspólnych wag, bez całego portable. Internetowa pętla uczenia wag pozostaje wyłączona.

'''
text=text[:start]+section+text[end:]
text=re.sub(r'^Ostatni wybrany zapis:.*$',f'Wagi odniesienia: wspólny trening, krok 10. Najnowszy wariant rozmowy: rozdzielone bieżące polecenie i pamięć — 24 października. [Raport]({link}).',text,flags=re.M)
(D/'README.md').write_text(text,encoding='utf-8')
history=(D/'HISTORIA_TSI.md').read_text(encoding='utf-8');heading='## 2026-10-24 — rozdzielenie bieżącego polecenia i pamięci rozmowy'
if heading not in history:history+=f'\n\n{heading}\n\nPo dwóch rundach treningu bez poprawy odłożonych rozmów porównano przepływy wejścia. Generator dostaje bieżące polecenie, oba enkodery pełną historię. Bez zmiany wag: dwie tury 1/8 → 8/8, trzy tury 0/8 → 8/8, chronione 56/56. Zapisano osobny wariant badawczy; aplikacji i portable nie zmieniono. Następne próby obejmą pytania zależne od wcześniejszych informacji. [Raport]({link}).\n'
(D/'HISTORIA_TSI.md').write_text(history,encoding='utf-8')
files=['README.md','HISTORIA_TSI.md',name,name.replace('.md','.json'),'docs/ROLE_ROZMOWY_I_TRENING_TSI_2026-10-24.md','docs/ROLE_ROZMOWY_I_TRENING_TSI_2026-10-24.json','docs/ODROZNIANIE_POLECENIA_OD_HISTORII_2026-10-24.md','docs/ODROZNIANIE_POLECENIA_OD_HISTORII_2026-10-24.json']
for filename in files:
    text=(D/filename).read_text(encoding='utf-8');assert 'C:/Users/' not in text and 'C:\\Users\\' not in text and 'file://' not in text
(W/'conversation-document-files.json').write_text(json.dumps(files,indent=2),encoding='utf-8')
print(json.dumps(summary,ensure_ascii=False))
