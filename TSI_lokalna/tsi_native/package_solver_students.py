"""Archive verified research students, retaining the prior accepted source model."""
from pathlib import Path
import json,shutil,hashlib,sys,torch
W=Path(__file__).resolve().parent
sys.path.insert(0,(str(__import__('pathlib').Path(__file__).resolve().parents[1] / 'tsi_general')))
from joint_core import restore_joint
torch.set_num_threads(2)
STAGE=W/'solver-logic-package-v1'
if STAGE.exists():raise RuntimeError('Preserve earlier package')
for name in ('artifacts','code','results'):(STAGE/name).mkdir(parents=True,exist_ok=True)
BASE=Path((str(__import__('pathlib').Path(__file__).resolve().parents[1] / 'tsi_general/training/joint-rehearsal-2026-10-21')))
shutil.copytree(BASE/'code',STAGE/'code',dirs_exist_ok=True)
names=('joint_core.py','question_matrix_dual.py','definition_matrix_dual.py','source_learning_joint.py','train_source_learning.py','math_student_joint.py','train_math_student.py','math_context_joint.py','train_math_context.py','evaluate_math_fresh.py','logic_student_joint.py','train_logic_student.py','logic_frame_joint.py','train_logic_frame.py','train_logic_frame_v3.py','logic_operator_joint.py','train_logic_operator.py','package_solver_students.py')
for name in names:shutil.copy2(W/name,STAGE/'code'/name)
shutil.copy2(W/'logic-operator-matrix-v1/candidate.pt',STAGE/'artifacts/model.pt')
shutil.copy2(BASE/'artifacts/model.pt',STAGE/'artifacts/rollback-source.pt')
experiments=('source-learning-v1','math-solver-student-v1','math-solver-context-v2','logic-teacher-v1','logic-frame-v2','logic-frame-v3','logic-operator-matrix-v1')
for experiment in experiments:
    target=STAGE/'results'/experiment;target.mkdir()
    for f in (W/experiment).glob('*.json'):shutil.copy2(f,target/f.name)
model=restore_joint(torch.load(STAGE/'artifacts/model.pt',weights_only=True));rows=json.loads((W/'dual-correction-curriculum-v1/dataset.json').read_text(encoding='utf-8'))['previous_test'];recall=[]
for r in rows:
    a=model.answer(r['prompt'],max_new_tokens=110);recall.append({**r,**a,'exact':a['text'].strip()==r['answer'].strip()})
assert sum(r['exact'] for r in recall)==8
(STAGE/'results/ordinary-recall.json').write_text(json.dumps(recall,ensure_ascii=False,indent=2),encoding='utf-8')
math=json.loads((W/'math-solver-context-v2/report.json').read_text());fresh=json.loads((W/'math-solver-context-v2/fresh-report.json').read_text());logic=json.loads((W/'logic-operator-matrix-v1/report.json').read_text())
metadata={'format':'tsi_logic_operator_joint_v1','parameters':sum(p.numel() for p in model.parameters()),'bytes':(STAGE/'artifacts/model.pt').stat().st_size,'sha256':hashlib.sha256((STAGE/'artifacts/model.pt').read_bytes()).hexdigest(),'ordinary_recall':'8/8','deployed':False}
(STAGE/'results/artifact.json').write_text(json.dumps(metadata,indent=2),encoding='utf-8')
lines=['# TSI — uczniowie solvera i logiki','', 'Stan: 21 października 2026. Lokalny pakiet badawczy, bez podmiany paneli. Zwykły odczyt źródeł zachowuje sprawdzone wcześniej wagi; ponowiono kontrolę 8/8. Poprzedni zaakceptowany model źródeł jest w rollback-source.pt.', '', '## Nauczyciel matematyki', '', 'SymPy przygotował 768 przykładów treningowych, 48 do doboru wag i 72 do testu. Pierwsze 800 kroków odczytu matematycznego dało 2/72. Następnie uczono wejściowe reprezentacje matematyczne oraz role liczb i działań na obu połówkach przez 1000 kroków. Nauczyciel nie jest wywoływany przez answer_math.', '', '| Rodzaj | Ponowiony zestaw | Świeży zestaw |','|---|---:|---:|']
for family in ('arithmetic','fractions','equations'):
    a=math['summary'][family];b=fresh[family];lines.append(f"| {family} | {a['correct']}/{a['n']} | {b['correct']}/{b['n']} |")
lines+=['','To za mało do niezawodnego liczenia. Zestawy obejmują zakresy znane z treningu; świeży zestaw wyklucza również wcześniej widziane odwrócenia przemiennych działań. Nie jest to sprawdzian ekstrapolacji na dowolne liczby.', '', '## Nauczyciel logiki', '', 'Bezpośredni uczony odczyt całej wypowiedzi uzyskał 36/39 na powtarzanych prostych przypadkach i 30/48 na nowych złożeniach. Jeden wariant roli wejściowej błędnie wybierał końcowe „Wynik: T/F/U”; oznaczono go jako niewiarygodny test wejścia i poprawiono wyznaczanie zakresu.', '', 'W dołączonym wariancie formalnym parser rozkłada składnię, a sieć o 483 parametrach oblicza wynik operatora z wektora operator/lewy stan/prawy stan. Nauczyciel podał wszystkie 39 kombinacji AND, OR, NOT, IMPLIES i EQUIV dla T/F/U. Sieć nie zawiera ręcznej tablicy zwracanych wyników; parser nie oblicza prawdy.', '', '| Sprawdzian formalnego wykonania | Wynik |','|---|---:|']
for key,title in [('atomic_rehearsal','Nauczone kombinacje operatorów'),('earlier_compositions','Wcześniejsze złożenia'),('fresh_nested','Nowe zagnieżdżone wyrażenia')]:
    r=logic['summary'][key];lines.append(f"| {title} | {r['correct']}/{r['n']} |")
lines+=['','Wszystkie elementarne stany operatorów należały do treningu; nowe są ich złożenia. To nie dowodzi rozumowania na dowolnym opisie słownym ani naprawy swobodnego generatora. Kontrola składni odrzuca m.in. brak argumentu lub nawiasu.', '', '## Użycie w istniejącym projekcie TSI', '', '`code/load_model.py` udostępnia load_model(). Zapisany model ma trzy odrębne wejścia:', '', '- `answer(tekst)` — wcześniejszy wspólny odczyt źródeł;', '- `answer_math(tekst)` — eksperymentalny uczeń matematyki, bez solvera podczas odpowiedzi;', '- `answer_logic(wyrażenie)` — formalne wyrażenie T/F/U rozłożone na kroki, z uczonymi operatorami i śladem.', '',f"Cały plik modelu: {metadata['parameters']:,} parametrów, {metadata['bytes']/1048576:.2f} MiB. Zapis obejmuje też pomocnicze głowice użyte do uczenia ról. Python i zależności nie są częścią pakietu.", '', '## Próba nieprzyjęta', '', 'Osobny trening 600 kroków poprawił rozpoznanie braku informacji z 9/13 do 13/13, ale pogorszył fakty z 37/40 do 31/40 i definicje z 7/30 do 4/30. Łącznie spadł z 53/85 do 48/85. Tych wag nie włączono do niniejszego modelu; raport zachowano w wynikach.']
(STAGE/'README.md').write_text('\n'.join(lines)+'\n',encoding='utf-8')
print(json.dumps(metadata),flush=True)
