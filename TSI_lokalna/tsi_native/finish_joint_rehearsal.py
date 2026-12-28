"""Record exact gains/losses and package a reversible rehearsal result."""
from pathlib import Path
import json,shutil,hashlib
W=Path(__file__).resolve().parent;OUT=W/'joint-rehearsal-protected-v1';RAW=W/'joint-rehearsal-v1'
report=json.loads((OUT/'report.json').read_text())
previous=W/'joint-core-training-v1'
pairs={'old_errors':'joint-historical-previous_error_test.json','original_sources':'joint-historical-original_sources.json','original_dev':'joint-historical-original_dev.json','dictionary_40':'joint-historical-earlier_dictionary_40.json','old_language':'joint-historical-old_language.json','new_definitions':'joint-definitions.json'}
comparisons={}
for group,baseline_file in pairs.items():
    before=json.loads((previous/baseline_file).read_text(encoding='utf-8'));after=json.loads((OUT/(group+'.json')).read_text(encoding='utf-8'))
    assert [r['prompt'] for r in before]==[r['prompt'] for r in after]
    comparisons[group]={'before':sum(r['exact'] for r in before),'after':sum(r['exact'] for r in after),'n':len(after),'repaired':[i+1 for i,(a,b) in enumerate(zip(before,after)) if not a['exact'] and b['exact']],'lost':[i+1 for i,(a,b) in enumerate(zip(before,after)) if a['exact'] and not b['exact']]}
before=json.loads((OUT/'baseline-fresh-facts.json').read_text(encoding='utf-8'));after=json.loads((OUT/'fresh_facts.json').read_text(encoding='utf-8'))
comparisons['fresh_facts']={'before':sum(r['exact'] for r in before),'after':sum(r['exact'] for r in after),'n':len(after),'repaired':[i+1 for i,(a,b) in enumerate(zip(before,after)) if not a['exact'] and b['exact']],'lost':[i+1 for i,(a,b) in enumerate(zip(before,after)) if a['exact'] and not b['exact']]}
historical=('old_errors','original_sources','original_dev','dictionary_40','old_language')
totals={k:sum(comparisons[g][k] for g in historical) for k in ('before','after','n')}
safe=not any(c['lost'] for c in comparisons.values())
improved=any(c['after']>c['before'] for c in comparisons.values())
result={'comparisons':comparisons,'historical_total':totals,'no_previous_correct_answers_lost':safe,'recommended':safe and improved,'selected_step':report['selected_step'],'without_hints':True,'deployed':False}
(OUT/'comparison.json').write_text(json.dumps(result,indent=2),encoding='utf-8')
STAGE=W/'joint-rehearsal-package-v1'
if STAGE.exists():raise RuntimeError('Preserve previous package')
for name in ('code','artifacts','results'):(STAGE/name).mkdir(parents=True,exist_ok=True)
BASE=Path((str(__import__('pathlib').Path(__file__).resolve().parents[1] / 'tsi_general/training/joint-core-2026-10-21')))
shutil.copytree(BASE/'code',STAGE/'code',dirs_exist_ok=True)
for name in ('train_joint_rehearsal.py','evaluate_rehearsal_reference.py','finish_joint_rehearsal.py','probe_half_hint.py','definition_matrix_dual.py','joint_core.py','rehearsed_joint.py','verify_rehearsal_protection.py','smoke_rehearsal_archive.py'):shutil.copy2(W/name,STAGE/'code'/name)
shutil.copy2(OUT/'candidate.pt',STAGE/'artifacts/model.pt');shutil.copy2(previous/'joint.pt',STAGE/'artifacts/rollback.pt')
shutil.copy2(RAW/'optimizer.pt',STAGE/'artifacts/last-optimizer.pt')
for f in OUT.glob('*.json'):shutil.copy2(f,STAGE/'results'/f.name)
shutil.copy2(W/'half-hint-v1/report.json',STAGE/'results/hint-experiment-before-training.json')
metadata={'parameters':report['parameters'],'bytes':(STAGE/'artifacts/model.pt').stat().st_size,'sha256':hashlib.sha256((STAGE/'artifacts/model.pt').read_bytes()).hexdigest()}
(STAGE/'results/artifact.json').write_text(json.dumps(metadata,indent=2),encoding='utf-8')
lines=['# TSI — powtórki i wycofywanie podpowiedzi','', 'Stan: 2026-10-21. Dwie aktywne połówki, wspólny dekoder. Trening odczytu odpowiedzi; obie wcześniej wytrenowane sieci i pamięci H512 zachowane bez zmiany wag. Osobne matryce uwagi, pozycji i bramki chronią wcześniejszy odczyt definicji przed kolizją z odczytem faktów. Podział wynika z istniejących ról terminu i objaśnienia, nie z listy konkretnych słów.', '', 'Wykonano 400 kroków. Każda partia: trzy zadania dotyczące faktów i jedna definicja jako powtórka. Podpowiedź trafiała tylko do drugiej połówki: co drugi krok na początku, później co czwarty, a w ostatnich 200 krokach była wyłączona. Osobne imiona, przedmioty i zadania służyły do końcowego sprawdzenia. Testów nie użyto do gradientów ani doboru kroku.', '', '**Wszystkie wyniki poniżej uzyskano bez podpowiedzi.** Liczymy pełne odpowiedzi zgodne z oczekiwanym tekstem, nie tylko właściwy numer źródła.', '', '| Zestaw | Przed | Po |','|---|---:|---:|']
for group,c in comparisons.items():lines.append(f"| {group} | {c['before']}/{c['n']} | {c['after']}/{c['n']} |")
lines+=['',f"Wcześniejsze zadania łącznie: **{totals['before']}/{totals['n']} → {totals['after']}/{totals['n']}**.",f"Czy zachowano każdą wcześniej poprawną odpowiedź w tych zestawach: **{'tak' if safe else 'nie'}**. Szczegóły naprawionych i utraconych przypadków zawiera comparison.json.",f"Wybrany krok: {report['selected_step']}. Obie sieci bazowe zachowane; nauczyły się macierze uwagi, pozycji i bramki kopiowania faktów. Poprzednie macierze odczytu definicji są zachowane wewnątrz tego samego pliku modelu.", '',f"Plik modelu: {metadata['bytes']/1048576:.2f} MiB, {metadata['parameters']:,} parametrów. model.pt to kandydat po powtórkach, rollback.pt to wcześniejszy model dwupołówkowy. last-optimizer.pt zawiera stan ostatniego kroku treningu wspólnego odczytu, przed dołączeniem chronionych macierzy definicji; nie jest samodzielnym punktem wznowienia chronionej wersji.", '', 'To ograniczony test czytania krótkich źródeł i składania odpowiedzi. Nie dowodzi jeszcze swobodnej rozmowy ani samodzielnego uczenia dowolnej wiedzy. Starsze zestawy są testami regresji historycznej, a nie nowymi ślepymi testami.', '', 'Model można wczytać przez code/load_model.py w otaczającym projekcie TSI. Działające panele nie zostały podmienione.']
(STAGE/'README.md').write_text('\n'.join(lines)+'\n',encoding='utf-8')
print(json.dumps(result),flush=True)
