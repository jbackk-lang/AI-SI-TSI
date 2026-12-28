from pathlib import Path
import shutil
W=Path(__file__).resolve().parent;R=Path((str(__import__('pathlib').Path(__file__).resolve().parents[1] / 'tsi_general/training/native-source-dialogue-2026-10-20')))
R.mkdir(exist_ok=False)
for name in ['native_generator.py','tokenizer.json','curriculum.json','curriculum-report.json','train.py']:shutil.copy2(W/name,R/name)
print(R)
