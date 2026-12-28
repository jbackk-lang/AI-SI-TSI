from pathlib import Path
import ast,datetime,json,shutil
W=Path(__file__).resolve().parent;APP=Path((str(__import__('pathlib').Path(__file__).resolve().parents[1] / 'tsi_general')));R=W/'dictionary-inquiry-20261025'
result=json.loads((R/'checks.json').read_text(encoding='utf-8'));assert result['passed']==result['total']==12
backup=APP/'backups'/('before-dictionary-inquiry-'+datetime.datetime.now().strftime('%Y%m%d-%H%M%S'));backup.mkdir(parents=True)
for name in ('lexicon_service.py','dictionary_inquiry.py'):
 ast.parse((W/name).read_text(encoding='utf-8'))
 if (APP/name).exists():shutil.copy2(APP/name,backup/name)
 shutil.copy2(W/name,APP/name)
(R/'deployment.json').write_text(json.dumps(dict(backup=str(backup),weights_changed=False,panel_changed=False),indent=2),encoding='utf-8')
print('Deployed dictionary inquiry; weights and panel unchanged.')
