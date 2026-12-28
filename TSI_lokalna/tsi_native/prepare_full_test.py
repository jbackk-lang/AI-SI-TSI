from pathlib import Path
w=Path('work/tsi-native-source');s=(w/'build_fresh_test.py').read_text(encoding='utf-8')
s=s.replace('rng=random.Random(22102026)','rng=random.Random(23102026)')
s=s.replace("used={r.get('family') for rows in old.values() for r in rows};", "used={r.get('family') for rows in old.values() for r in rows};used.update(r['family'] for r in json.loads((w/'joint-v1/fresh-test.json').read_text(encoding='utf-8')));")
s=s.replace("['Helena','Robert','Iwona','Filip']", "['Dorota','Wiktor','Lucyna','Artur']").replace("['parasol','walizkę','aparat','kompas']", "['długopis','plecak','telefon','zegarek']")
s=s.replace('Jaki przedmiot ma teraz {name}?','Jaką rzecz posiada {name}?')
s=s.replace("joint-v1/fresh-test", "full-text-v1/fresh-test")
# Read the previous holdout from joint-v1, not the new target.
s=s.replace("(w/'full-text-v1/fresh-test.json').read_text", "(w/'joint-v1/fresh-test.json').read_text", 1)
(w/'build_full_text_test.py').write_text(s,encoding='utf-8')
