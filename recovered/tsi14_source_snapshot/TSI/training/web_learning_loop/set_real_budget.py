from pathlib import Path
p=Path('work/tsi-native-source/unlock_probe.py');s=p.read_text(encoding='utf-8').replace("budget=96 if mode=='longer_budget' else 48", "budget=200 if mode=='longer_budget' else 110");p.write_text(s,encoding='utf-8')
