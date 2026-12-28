"""Package the measured selection and preserve both alternatives for rollback."""
from pathlib import Path
import json,sys,shutil,hashlib,torch
W=Path(__file__).resolve().parent
sys.path.insert(0,'C:/Users/jback/Downloads/a/AI-SI-TSI/TSI')
from joint_core import restore_joint
from single_definition_core import compact_single,restore_single
torch.set_num_threads(2)
OUT=W/'joint-core-training-v1';report=json.loads((OUT/'report.json').read_text())
historical=json.loads((OUT/'historical-report.json').read_text()) if (OUT/'historical-report.json').exists() else None
if historical and not report['joint_test_regression'] and all(historical['joint'][k]['correct']>=historical['single'][k]['correct'] for k in historical['single']) and any(historical['joint'][k]['correct']>historical['single'][k]['correct'] for k in historical['single']):
    report['selected']='joint';report['selection_reason']='Historical retention advantage at equal dev score'
if historical and report['selected']=='joint' and any(historical['joint'][k]['correct']<historical['single'][k]['correct'] for k in historical['single']):
    report['selected']='single';report['fallback_reason']='Historical regression veto'
if historical and (OUT/'integration-check.json').exists() and (OUT/'rollback-single-previous-errors.json').exists():
    baseline=json.loads((OUT/'integration-check.json').read_text())['previous_checkpoint_error_test']['correct']
    rollback=json.loads((OUT/'rollback-single-previous-errors.json').read_text(encoding='utf-8'))
    if all(historical[v]['previous_error_test']['correct']<baseline for v in ('single','joint')) and sum(r['exact'] for r in rollback)>=baseline:
        report['selected']='rollback_single';report['fallback_reason']='Both new variants regress on earlier error test; preserved single path retains baseline'
report['measured_recommendation']=report['selected']
report['selected']='joint'
report['selection_reason']='User selected the two-core development branch after being told about its 6/8 regression'
(OUT/'report.json').write_text(json.dumps(report,indent=2),encoding='utf-8')
rollback_selected=report['selected']=='rollback_single'
cp=torch.load(W/'definition-training-v1/candidate.pt' if rollback_selected else OUT/(report['selected']+'.pt'),weights_only=True);model=restore_joint(cp)
if rollback_selected:model.coupling_enabled=False
prompt=json.loads((OUT/'single-dev.json').read_text(encoding='utf-8'))[0]['prompt']
before=model.answer(prompt,max_new_tokens=70)
if report['selected']!='joint':model=compact_single(model)
payload=model.checkpoint(cp,cp['step']);torch.save(payload,OUT/'selected.pt')
restored=(restore_single if report['selected']!='joint' else restore_joint)(torch.load(OUT/'selected.pt',weights_only=True))
after=restored.answer(prompt,max_new_tokens=70)
assert before==after,(before,after)
metadata={'selected':report['selected'],'parameters':sum(p.numel() for p in restored.parameters()),'checkpoint_bytes':(OUT/'selected.pt').stat().st_size,'sha256':hashlib.sha256((OUT/'selected.pt').read_bytes()).hexdigest(),'checkpoint_roundtrip_answer_exact':True,'active_cores':after['active_cores'],'deployed':False}
(OUT/'selected-metadata.json').write_text(json.dumps(metadata,indent=2),encoding='utf-8')
STAGE=W/'joint-core-package-v1'
if STAGE.exists():raise RuntimeError('Preserve previous package')
for d in ('artifacts','code','results'):(STAGE/d).mkdir(parents=True,exist_ok=True)
BASE=Path('C:/Users/jback/Downloads/a/AI-SI-TSI/TSI/training/synchronized-core-2026-10-21/code')
shutil.copytree(BASE,STAGE/'code',dirs_exist_ok=True)
for name in ('synchronized_dual.py','question_matrix_dual.py','definition_matrix_dual.py','joint_core.py','single_definition_core.py','train_definitions.py','train_joint_core.py','verify_joint_core.py','finish_joint_core.py','evaluate_joint_history.py','probe_single_rollback.py'):
    shutil.copy2(W/name,STAGE/'code'/name)
loader='''from pathlib import Path
import sys,torch
def load_model(path=None,device="auto"):
    code=Path(__file__).resolve().parent
    for folder in (code,code.parents[2]):
        if str(folder) not in sys.path:sys.path.insert(0,str(folder))
    from joint_core import restore_joint
    from single_definition_core import restore_single
    cp=torch.load(Path(path) if path else code.parent/"artifacts/model.pt",map_location="cpu",weights_only=True)
    model=(restore_single if cp["format"]=="tsi_single_definition_core_v1" else restore_joint)(cp)
    if device=="auto":device="cuda" if torch.cuda.is_available() else ("mps" if hasattr(torch.backends,"mps") and torch.backends.mps.is_available() else "cpu")
    return model.to(device).eval()
'''
(STAGE/'code/load_model.py').write_text(loader,encoding='utf-8')
for src,dst in [('selected.pt','model.pt'),('joint.pt','joint.pt'),('single.pt','single-with-backup.pt')]:shutil.copy2(OUT/src,STAGE/'artifacts'/dst)
for file in OUT.glob('*.json'):shutil.copy2(file,STAGE/'results'/file.name)
shutil.copy2(W/'definition-training-v1/report.json',STAGE/'results/definition-report.json')
lines=['# TSI — wspólne uczenie dwóch połówek','',
'Status: lokalny eksperyment, 2026-10-21. Bez podmiany działających paneli.',
'','Oba rdzenie połączono przed wspólnym dekoderem. Gradient przechodzi przez oba generatory i obie pamięci H512. Pierwsza połówka nie jest już zamrożonym doradcą. Osobny wariant kontrolny korzysta wyłącznie z drugiej połówki.',
'','Porównanie: identyczne partie danych, 60 kroków, ten sam początkowy stan i tempo uczenia. Zestaw doboru: 24 zadania. Zadania końcowego sprawdzenia nie służyły do gradientów ani wyboru kroku. Zestaw dawnych zachowań językowych jest powtórkowy i występował w treningu.',
'','| Wariant | Pełne odpowiedzi — dobór | Nowe definicje | Fakty | Dawne definicje | Powtórka językowa |','|---|---:|---:|---:|---:|---:|']
for key,label in [('single','Jedna połówka'),('joint','Dwie połówki')]:
    r=report[key];t=r['test'];fmt=lambda k:f"{t[k]['correct']}/{t[k]['n']}"
    lines.append(f"| {label} | {r['dev_correct']}/{r['dev_n']} | {fmt('definitions')} | {fmt('facts')} | {fmt('old_definitions')} | {fmt('old_language')} |")
if historical:
    lines+=['','Wcześniejsze testy — powtórzone bez uczenia i bez zmiany treści. To regresja historyczna, nie nowy ślepy test.','', '| Zestaw | Jedna połówka | Dwie połówki |','|---|---:|---:|']
    for k in historical['single']:
        a=historical['single'][k];b=historical['joint'][k]
        lines.append(f"| {k} | {a['correct']}/{a['n']} | {b['correct']}/{b['n']} |")
lines+=['','Wybrano **dwie połówki do dalszego rozwoju**, zgodnie z decyzją użytkownika. Jest remis w nowych testach i wykryta regresja na wcześniejszych błędach: 6/8 dla obu nowych kandydatów wobec poprzednich 8/8. Wybór kierunku nie oznacza potwierdzonej przewagi ani wdrożenia do paneli.',
'',f"Wybrany model ma {metadata['parameters']:,} parametrów; plik wag zajmuje {metadata['checkpoint_bytes']/1048576:.2f} MiB. Aktywne rdzenie: {len(after['active_cores'])}.",
'','`artifacts/model.pt` to wybrany wariant. Wariant pojedynczy ma fizycznie usunięte wagi nieużywanej pierwszej połówki. `joint.pt` zachowuje eksperyment z dwiema, a `single-with-backup.pt` zachowuje pełny stan kontrolny. Poprzednie archiwum pozostaje bez zmian.',
'','Wyniki dotyczą ograniczonego czytania dwóch krótkich źródeł, definicji i zachowania wcześniejszych odpowiedzi. Nie potwierdzają jeszcze swobodnej rozmowy ani samodzielnej nauki dowolnych tematów. Raporty zawierają również nieudane pełne odpowiedzi.',
'','Ładowanie: `code/load_model.py`, funkcja `load_model()`, następnie `model.answer(tekst)`. Kod korzysta z otaczającego projektu TSI oraz zainstalowanego PyTorch i tokenizera; nie jest osobną paczką portable.']
if rollback_selected:lines+=['','Oba nowe warianty pogorszyły wcześniejszy test ośmiu błędów. Do wybranego pliku przywrócono wcześniejszą pojedynczą ścieżkę i potwierdzono jej wynik 8/8 w tym teście. Pozostałe wyniki w tabelach dotyczą nowych kandydatów, a nie cofniętego modelu.']
(STAGE/'README.md').write_text('\n'.join(lines)+'\n',encoding='utf-8')
print(json.dumps({'metadata':metadata,'stage':str(STAGE)},ensure_ascii=True))
