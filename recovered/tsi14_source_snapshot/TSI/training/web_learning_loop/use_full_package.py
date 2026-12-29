from pathlib import Path
p=Path('work/tsi-native-source/evaluate_full_text.py');s=p.read_text(encoding='utf-8').replace("full-text-v1/candidate.pt", "full-text-v1/model.pt");p.write_text(s,encoding='utf-8')
