from pathlib import Path
import datetime,json,os,shutil
W=Path(__file__).resolve().parent;S=W/'lexicon-deployment-20261025';APP=Path((str(__import__('pathlib').Path(__file__).resolve().parents[1] / 'tsi_general')));R=W/'meaning-network-20261025'
checks=json.loads((S/'checks.json').read_text());unit=json.loads((R/'checks.json').read_text());web=json.loads((R/'online-check.json').read_text())
assert checks['passed']==checks['total'] and unit['passed']==unit['total'] and web['candidates']>0 and not web['error']
assert not (APP/'data/meaning_network').exists(),'Preserve existing network'
backup=APP/'backups'/('before-meaning-network-'+datetime.datetime.now().strftime('%Y%m%d-%H%M%S'));backup.mkdir(parents=True)
for name in ('assistant.py','server.py','offline_dictionary.py'):shutil.copy2(APP/name,backup/name)
shutil.copy2(APP/'web/index.html',backup/'index.html')
target=APP/'data/meaning_network';target.mkdir();shutil.copy2(R/'network.sqlite',target/'network.sqlite');shutil.copy2(R/'manifest.json',target/'manifest.json')
for name in ('meaning_network.py','new_word_buffer.py','lexicon_service.py','offline_dictionary.py','assistant.py','server.py'):
 temporary=APP/(name+'.new');shutil.copy2(S/name,temporary);os.replace(temporary,APP/name)
temporary=APP/'web/index.html.new';shutil.copy2(S/'index.html',temporary);os.replace(temporary,APP/'web/index.html')
record=dict(deployed=True,backup=str(backup),dictionary_words=114215,meaning_senses=172772,neural_weights_changed=False,new_readout_still_disabled=True,portable_updated=False)
(S/'deployment.json').write_text(json.dumps(record,indent=2),encoding='utf-8');print(json.dumps(record))
