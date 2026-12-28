from pathlib import Path
import json,random,hashlib
w=Path('work/tsi-native-source');rng=random.Random(23102026);old=json.loads((w/'curriculum.json').read_text(encoding='utf-8'));used={r.get('family') for rows in old.values() for r in rows};used.update(r['family'] for r in json.loads((w/'joint-v1/fresh-test.json').read_text(encoding='utf-8')));terms=json.loads(Path('work/tsi-math-reference/glossary-enriched.json').read_text(encoding='utf-8'));pool=[r for r in terms if r['id'] not in used and r.get('pl') and 40<=len(r.get('definition_pl',''))<=160];previous_definitions={r['answer'].rsplit(' [S',1)[0].strip().casefold() for values in old.values() for r in values if r.get('kind')=='source_definition'};pool=[r for r in pool if r['definition_pl'].strip().casefold() not in previous_definitions];rng.shuffle(pool);assert len(pool)>=24
rows=[]
for i,t in enumerate(pool[:16]):
 d=pool[(i+5)%24];sid='S1' if i%2 else 'S2';other='S2' if sid=='S1' else 'S1';blocks=[f'[{sid}] {t["pl"]}: {t["definition_pl"]}',f'[{other}] {d["pl"]}: {d["definition_pl"]}'];rng.shuffle(blocks)
 rows.append({'prompt':'Źródła:\n'+'\n'.join(blocks)+'\nPytanie: Wskaż, co opisuje pojęcie '+t['pl']+', zgodnie z tym materiałem.','answer':t['definition_pl']+' ['+sid+']','expected_source':sid,'kind':'source_definition','family':t['id'],'provenance':t.get('source'),'source_license':t.get('license')})
for i,name in enumerate(['Dorota','Wiktor','Lucyna','Artur']):
 for j,obj in enumerate(['długopis','plecak','telefon','zegarek']):
  sid='S1' if (i+j)%2 else 'S2'
  rows.append({'prompt':f'Źródło [{sid}]: {name} ma {obj}.\nPytanie: Jaką rzecz posiada {name}?','answer':f'{name} ma {obj}. [{sid}]','expected_source':sid,'kind':'dialogue_grounded','family':name+'-'+obj})
for i,t in enumerate(pool[16:24]):
 q=['Jaka jest godzina mojego spotkania?','Kto przyjdzie jutro na zebranie?','Ile kosztuje mój bilet?','Kiedy otwierają sklep obok mojego domu?'][i%4]
 rows.append({'prompt':f'Źródło [S1]: {t["definition_pl"]}\nPytanie: {q}','answer':'Podane źródło nie zawiera tej informacji.','kind':'missing_source','family':t['id']})
assert not {r['prompt'] for r in rows}&{r['prompt'] for values in old.values() for r in values}
assert not {r['family'] for r in rows}&used
payload=json.dumps(rows,ensure_ascii=False,indent=2);(w/'full-text-v1/fresh-test.json').write_bytes(payload.encode('utf-8'));(w/'full-text-v1/fresh-test-manifest.json').write_text(json.dumps({'rows':len(rows),'sha256':hashlib.sha256(payload.encode()).hexdigest(),'families_disjoint_from_all_previous_splits':True,'used_for_training':False},indent=2),encoding='utf-8');print('Frozen fresh test:',len(rows),'rows; disjoint concepts and names/objects')
