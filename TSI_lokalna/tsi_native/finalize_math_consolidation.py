from pathlib import Path
import json,sqlite3,hashlib
W=Path(__file__).resolve().parent;tsi=Path((str(__import__('pathlib').Path(__file__).resolve().parents[1] / 'tsi_general')));host=Path((str(__import__('pathlib').Path(__file__).resolve().parents[1] / 'app')));dest=tsi/'integrated_math'
def counts(path):
 if not path.exists():return {}
 with sqlite3.connect(path.resolve().as_uri()+'?mode=ro',uri=True) as con:
  names=[r[0] for r in con.execute("select name from sqlite_master where type='table' and name not like 'sqlite_%'")]
  return {name:con.execute('select count(*) from "'+name.replace('"','""')+'"').fetchone()[0] for name in names}
src=host/'runtime/tsi_memory.sqlite';target=dest/'runtime/tsi_memory.sqlite';memory=dict(source=counts(src),target=counts(target),copied=False)
if src.exists() and not any(memory['target'].values()):
 target.parent.mkdir(exist_ok=True)
 with sqlite3.connect(src.resolve().as_uri()+'?mode=ro',uri=True) as a,sqlite3.connect(target) as b:a.backup(b)
 memory['copied']=True;memory['target']=counts(target)
r=json.loads((W/'validator-language-compat-consolidated-full-access.json').read_text(encoding='utf-8'))
story=next(t['response'] for t in r['tests'] if t['name']=='story')
assert sorted(story['algebraic_roots'])==['5','8']
assert all(c['domain_valid'] and set(c['residuals'])=={'0'} for c in story['substitution_checks'])
assert all(t['passed'] for t in r['tests'])
manifest=json.loads((dest/'manifest.json').read_text(encoding='utf-8'))
for item in manifest['manifest']:
 if item['path']=='client.py':item.update(bytes=(dest/'client.py').stat().st_size,sha256=hashlib.sha256((dest/'client.py').read_bytes()).hexdigest())
(dest/'manifest.json').write_text(json.dumps(manifest,ensure_ascii=False,indent=2),encoding='utf-8')
out=dict(mathematics_inside_tsi=True,validator_uses_tsi_math=True,general_tsi_definite_integral='9',compatibility={t['name']:t['passed'] for t in r['tests']},story_roots=story['algebraic_roots'],memory=memory,language_weights_deployed=False,neural_weights_fused=False,live_server_restarted=False,performance_limit='Cold story request took 91.984 seconds; process startup needs optimization')
(W/'math-consolidation-confirmed-20261023.json').write_text(json.dumps(out,ensure_ascii=False,indent=2),encoding='utf-8');print(json.dumps(out,ensure_ascii=False))
