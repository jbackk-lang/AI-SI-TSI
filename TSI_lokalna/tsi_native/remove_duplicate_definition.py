from pathlib import Path
p=Path('work/tsi-native-source/build_fresh_test.py');s=p.read_text(encoding='utf-8-sig');s=s.replace(";rng.shuffle(pool);assert len(pool)>=24", ";previous_definitions={r['answer'].rsplit(' [S',1)[0].strip().casefold() for values in old.values() for r in values if r.get('kind')=='source_definition'};pool=[r for r in pool if r['definition_pl'].strip().casefold() not in previous_definitions];rng.shuffle(pool);assert len(pool)>=24")
p.write_text(s,encoding='utf-8')
