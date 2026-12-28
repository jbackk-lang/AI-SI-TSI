from pathlib import Path
import shutil,json
W=Path(__file__).resolve().parent;S=W/'open-dialogue-2026-10-21'
D=Path((str(__import__('pathlib').Path(__file__).resolve().parents[1] / 'tsi_general/training/open-dialogue-2026-10-21')))
assert (S/'run-v2/report.json').exists()
if D.exists():raise RuntimeError('Preserve existing archive')
D.mkdir(parents=True)
for name in ('prepare_open_dialogue.py','curate_open_dialogue.py','train_open_dialogue.py','evaluate_open_dialogue.py'):
    shutil.copy2(W/name,D/name)
for name in ('curated.json','audit.json','manifest.json','SOURCE_LICENSE','SOURCE_README.md','RESULT.md'):
    shutil.copy2(S/name,D/name)
shutil.copytree(S/'run-v2',D/'run-v2')
note='Trening własnego generatora TSI na oczyszczonych rozmowach. Wagi obu generatorów zmienione; model produkcyjny pozostaje niezmieniony. Licencja zewnętrznych rozmów: SOURCE_LICENSE. Pełne dane, kontrola jakości i raporty obok. Ocena swobodnej rozmowy wymaga czytania wypowiedzi, a nie tylko spadku NLL.\n'
(D/'README.md').write_text(note,encoding='utf-8')
print(json.dumps({'archive':str(D),'production_model_changed':False}))
