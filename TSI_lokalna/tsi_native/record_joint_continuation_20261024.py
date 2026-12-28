"""Record a rejected continuation without promoting it or changing deployment."""
from pathlib import Path
import json
W=Path(__file__).resolve().parent
R=W/'language-foundation-20261024-v1/joint-context-2'
D=W/'publish-readmes-20261023/AI-SI-TSI'
result=json.loads((R/'generator-result.json').read_text(encoding='utf-8'))
held=json.loads((R/'held-summary.json').read_text(encoding='utf-8'))
protected=json.loads((R/'protected56.json').read_text(encoding='utf-8'))
weights=json.loads((R/'weight-update-step-5.json').read_text(encoding='utf-8'))
assert protected['total']==56 and all(r['causal_greedy_exact'] for r in protected['proof'])
assert held['before']['dialogue_exact']==1 and held['after']['dialogue_exact']==0
registry=json.loads((W/'MODEL_FOR_NEXT_TESTS.json').read_text(encoding='utf-8'))
assert registry['latest_trained']['sha256']==result['parent_sha256']
report=dict(date='2026-10-24',attempted_updates=result['attempted_training_steps'],
    retained_checkpoint_step=result['steps'],protected_correct=56,protected_total=56,
    teaching_correct=result['focus_exact'],teaching_total=result['focus_total'],
    held_before=held['before'],held_after=held['after'],
    both_encoders_updated=all(weights[k]['changed_tensors']>0 for k in ['encoder_0','encoder_1']),
    frozen_rules_unchanged=weights['frozen_rules_unchanged'],
    promoted=False,application_deployed=False,internet_training=False,
    decision='Keep the previous research model; continuation worsened held-out dialogue replies.')
(R/'decision.json').write_text(json.dumps(report,ensure_ascii=False,indent=2),encoding='utf-8')
name='docs/KONTYNUACJA_WSPOLNEGO_TRENINGU_2026-10-24.md'
doc='''# Kontynuacja wspólnego treningu — 24 października 2026

**Kontynuacja nie poprawiła rozmowy. Zachowano poprzedni model badawczy.**

| Próba | Przed kontynuacją | Zachowany zapis kontynuacji |
|---|---:|---:|
| Chronione odpowiedzi | 56/56 | 56/56 |
| Uczone rozmowy | 8/56 | 8/56 |
| Odłożone kombinacje rozmów | 1/8 | 0/8 |
| Pierwsza odpowiedź bez historii w odłożonej próbie | 8/8 | 8/8 |

Wykonano dziesięć głównych aktualizacji. Zapis po piątej zachował 56 chronionych odpowiedzi; po dziesiątej wynik spadł do 47/48 dawnych oraz 7/8 nowych. Gorszych wag nie wybrano. Niezależny odczyt zapisu po piątej aktualizacji potwierdził 56/56, ale osiem odłożonych rozmów wykazało pogorszenie z 1/8 do 0/8. Dlatego również ten zapis nie zastępuje wcześniejszego modelu badawczego.

Przykład: po wcześniejszym „Dzień dobry” na „Dziękuję” sieć odpowiedziała „Dzień dobry!.”. Na prośbę o zdanie o lesie po rozmowie powitalnej odpowiedziała „Proszę bardzo.”. Pierwsze odpowiedzi pozostały poprawne, trudność dotyczy wykorzystania historii i aktualnego polecenia.

Oba enkodery oraz generator były trenowane wspólnie. W każdym enkoderze zmieniło się 71 tensorów, w tym osiem tensorów pamięci H512. Sześć macierzy reguł pozostało bez zmian. Sam przepływ gradientów jest potwierdzony; ta runda nie osiągnęła wymaganego poziomu rozmowy.

Domyślnego modelu aplikacji, integracji MUZ i walidatora ani portable nie zmieniono. Pętla internetowego uczenia wag pozostaje wyłączona. Dalsza praca wymaga poprawy rozróżniania aktualnego polecenia i wcześniejszych wypowiedzi, z zachowaniem powtórek oraz kontroli regresji. Model nadal ma 23 542 811 parametrów; wspólny plik wag zajmuje około 94,67 MB, bez całego środowiska portable.
'''
(D/name).write_text(doc,encoding='utf-8')
(D/name.replace('.md','.json')).write_text(json.dumps(report,ensure_ascii=False,indent=2),encoding='utf-8')
link='https://github.com/jbackk-lang/AI-SI-TSI/blob/main/'+name
readme=(D/'README.md').read_text(encoding='utf-8')
marker='## Rozmowa z historią — najnowszy etap 24 października'
start=readme.index(marker);end=readme.index('## TIMDR —',start)
section=marker+f'''

**Oba enkodery H512 i generator uczą się wspólnie.** Zachowany model badawczy: **56/56** chronionych odpowiedzi, **8/56** uczonych rozmów i **1/8** nowych kombinacji.

Dalszy trening nie poprawił wyniku: nowe rozmowy spadły do **0/8**, mimo zachowanych 56/56 wcześniejszych odpowiedzi. Kontynuacji nie przyjęto; pozostaje poprzedni model. [Wyniki ostatniej rundy]({link}).

Swobodna rozmowa nadal nie osiągnęła wymaganego poziomu. Domyślnych wag aplikacji nie podmieniono. Model ma **23 542 811 parametrów**, a wspólny plik wag zajmuje **94,67 MB**. Internetowa pętla uczenia wag pozostaje wyłączona.

[Porównanie wcześniejszych sposobów treningu](https://github.com/jbackk-lang/AI-SI-TSI/blob/main/docs/WSPOLNY_TRENING_KONTEKSTU_TSI_2026-10-24.md).

'''
(D/'README.md').write_text(readme[:start]+section+readme[end:],encoding='utf-8')
history=(D/'HISTORIA_TSI.md').read_text(encoding='utf-8')
heading='## 2026-10-24 — odrzucona kontynuacja wspólnego treningu'
if heading not in history:
    history+=f'\n\n{heading}\n\nKontynuacja ze zgodnego kompletu wag obu enkoderów i generatora: zachowany zapis 56/56, uczone rozmowy 8/56, odłożone kombinacje 1/8 → 0/8. Późniejszy zapis dodatkowo pogorszył chronione odpowiedzi. Zachowano poprzedni model badawczy; wdrożenia nie zmieniono. [Raport]({link}).\n'
(D/'HISTORIA_TSI.md').write_text(history,encoding='utf-8')
names=['README.md','HISTORIA_TSI.md',name,name.replace('.md','.json')]
for n in names:
    text=(D/n).read_text(encoding='utf-8')
    assert 'C:/Users/' not in text and 'C:\\Users\\' not in text and 'file://' not in text
(W/'conversation-document-files.json').write_text(json.dumps(names,indent=2),encoding='utf-8')
print(json.dumps(report,ensure_ascii=False))
