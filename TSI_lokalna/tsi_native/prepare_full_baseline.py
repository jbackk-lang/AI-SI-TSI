from pathlib import Path
w=Path('work/tsi-native-source');s=(w/'evaluate_joint_fresh.py').read_text(encoding='utf-8').replace("joint-v1/fresh-test", "full-text-v1/fresh-test").replace("joint-v1/fresh-report.json", "full-text-v1/baseline-fresh-report.json");(w/'evaluate_full_baseline.py').write_text(s,encoding='utf-8')
