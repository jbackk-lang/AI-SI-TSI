from pathlib import Path
import ast,datetime,json,shutil
W=Path(__file__).resolve().parent;APP=Path((str(__import__('pathlib').Path(__file__).resolve().parents[1] / 'tsi_general')));R=W/'lesson-reader-20261025'
for name,total in [('checks.json',12),('quantity-checks.json',23)]:
 result=json.loads((R/name).read_text(encoding='utf-8'));assert result['passed']==result['total']==total
files=['lexicon_service.py','topic_lessons.py','lesson_reader.py','quantity_relation_matrix.py']
backup=APP/'backups'/('before-lesson-reader-'+datetime.datetime.now().strftime('%Y%m%d-%H%M%S'));backup.mkdir(parents=True)
for name in files:
 ast.parse((W/name).read_text(encoding='utf-8'))
 if (APP/name).exists():shutil.copy2(APP/name,backup/name)
 shutil.copy2(W/name,APP/name)
(R/'deployment.json').write_text(json.dumps(dict(files=files,backup=str(backup),weights_changed=False,panel_changed=False),indent=2),encoding='utf-8');print('Deployed lesson reader with backup; no weight or panel changes.')
