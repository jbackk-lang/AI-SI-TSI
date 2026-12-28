from pathlib import Path
import ast,json,shutil,datetime
W=Path(__file__).resolve().parent
assert json.loads((W/'natural-question-roles-validation-20261023.json').read_text(encoding='utf-8'))['passed']
assert json.loads((W/'position-capacity-validation-20261023.json').read_text(encoding='utf-8'))['checkpoint_roundtrip_exact']
src=(W/'question_matrix_dual.py').read_text(encoding='utf-8');tree=ast.parse(src);lines=src.splitlines(keepends=True)
position=next(n for n in tree.body if isinstance(n,ast.ClassDef) and n.name=='PointerPositionMatrix');newclass=''.join(lines[position.lineno-1:position.end_lineno])
klass=next(n for n in tree.body if isinstance(n,ast.ClassDef) and n.name=='QuestionMatrixDual');method=next(n for n in klass.body if isinstance(n,ast.FunctionDef) and n.name=='question_roles');newmethod=''.join(lines[method.lineno-1:method.end_lineno])
roots=[Path((str(__import__('pathlib').Path(__file__).resolve().parents[1] / 'tsi_general/training/web_learning_loop'))),Path('C:/Users/jback/Downloads/a/TSI-MUZ/tsi_shared/dual_task_runtime'),Path((str(__import__('pathlib').Path(__file__).resolve().parents[1] / 'app/tsi_shared/dual_task_runtime')))];changed=[]
for root in roots:
 p=root/'question_matrix_dual.py';s=p.read_text(encoding='utf-8');ls=s.splitlines(keepends=True);t=ast.parse(s)
 pc=next(n for n in t.body if isinstance(n,ast.ClassDef) and n.name=='PointerPositionMatrix');qc=next(n for n in t.body if isinstance(n,ast.ClassDef) and n.name=='QuestionMatrixDual');qm=next(n for n in qc.body if isinstance(n,ast.FunctionDef) and n.name=='question_roles')
 replacements=[(pc.lineno-1,pc.end_lineno,newclass),(qm.lineno-1,qm.end_lineno,newmethod)]
 for start,end,value in sorted(replacements,reverse=True):ls[start:end]=[value]
 result=''.join(ls);ast.parse(result)
 b=root/'backups'/('reader-input-support-'+datetime.datetime.now().strftime('%Y%m%d-%H%M%S'));b.mkdir(parents=True);shutil.copy2(p,b/p.name);p.write_text(result,encoding='utf-8');changed.append(str(p))
(W/'reader-support-deployment-20261023.json').write_text(json.dumps({'changed':changed,'weights_changed':False,'position_tables_not_expanded_in_active_weights':True,'live_processes_restarted':False},ensure_ascii=False,indent=2),encoding='utf-8');print(json.dumps({'changed':len(changed),'weights_changed':False}))
