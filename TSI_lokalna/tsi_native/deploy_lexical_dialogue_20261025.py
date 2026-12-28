from pathlib import Path
import ast,datetime,json,shutil
W=Path(__file__).resolve().parent;APP=Path((str(__import__('pathlib').Path(__file__).resolve().parents[1] / 'tsi_general')));R=W/'lexicon-conversation-fix-20261025'
assert json.loads((R/'checks.json').read_text())['passed']==13
assert json.loads((R/'lesson-checks.json').read_text())['passed']==10
files={'assistant.py':R/'assistant.py','lexicon_service.py':W/'lexicon_service.py','topic_lessons.py':W/'topic_lessons.py'}
for source in files.values():ast.parse(source.read_text(encoding='utf-8'))
backup=APP/'backups'/('before-lexical-dialogue-'+datetime.datetime.now().strftime('%Y%m%d-%H%M%S'));backup.mkdir(parents=True)
for name,source in files.items():
 if (APP/name).exists():shutil.copy2(APP/name,backup/name)
 shutil.copy2(source,APP/name)
manifest=APP/'data/meaning_network/manifest.json';shutil.copy2(manifest,backup/'meaning-network-manifest.json')
data=json.loads(manifest.read_text(encoding='utf-8'));original=json.loads((APP/'data/offline_dictionary/manifest.json').read_text(encoding='utf-8'))
for key in ('license_notice','extractor','download_url'):data[key]=original[key]
manifest.write_text(json.dumps(data,ensure_ascii=False,indent=2),encoding='utf-8')
(R/'deployment.json').write_text(json.dumps(dict(files=list(files),backup=str(backup),neural_weights_changed=False,panel_changed=False),indent=2),encoding='utf-8')
print('Deployed lexical dialogue and topic lesson backend; panel and neural weights unchanged.')
