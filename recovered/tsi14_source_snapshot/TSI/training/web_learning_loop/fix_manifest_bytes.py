from pathlib import Path
p=Path('work/tsi-native-source/build_fresh_test.py');s=p.read_text(encoding='utf-8');s=s.replace(".write_text(payload,encoding='utf-8')", ".write_bytes(payload.encode('utf-8'))");p.write_text(s,encoding='utf-8')
