from pathlib import Path
import json,ast,shutil,datetime,urllib.parse
P=Path((str(__import__('pathlib').Path(__file__).resolve().parents[1] / 'tsi_general/training/web_learning_loop')));p=P/'web_learning_loop.py';s=p.read_text(encoding='utf-8')
b=P/'snapshots'/('before-retry-ledger-'+datetime.datetime.now().strftime('%Y%m%d-%H%M%S'));b.mkdir(parents=True);shutil.copy2(p,b/p.name);shutil.copy2(P/'source_curriculum.py',b/'source_curriculum.py')
q=P/'sources/quarantine-quality.json';retired=json.loads(q.read_text(encoding='utf-8')) if q.exists() else []
web=json.loads((P/'web_rows.json').read_text(encoding='utf-8'));memory=json.loads((P/'memory.json').read_text(encoding='utf-8'))
rows=[r['row'] for r in retired]+[r for r in web if r['prompt'] in memory]
keys=sorted({urllib.parse.unquote(r['source_url']).rstrip('/').casefold() for r in rows})
(P/'previously-trained-sources.json').write_text(json.dumps(keys,ensure_ascii=False,indent=2),encoding='utf-8')
(P/'retired-source-prompts.json').write_text(json.dumps([r['row']['prompt'] for r in retired],ensure_ascii=False,indent=2),encoding='utf-8')
s=s.replace("rejected_prompts={r['row']['prompt'] for r in rejected}","rejected_prompts={r['row']['prompt'] for r in rejected} | set(json.loads((P/'retired-source-prompts.json').read_text(encoding='utf-8')))")
s=s.replace('curriculum(active_web,memory)',"curriculum(active_web,memory,json.loads((P/'previously-trained-sources.json').read_text(encoding='utf-8')))")
c=P/'source_curriculum.py';cs=c.read_text(encoding='utf-8').replace('def curriculum(rows,memory):','def curriculum(rows,memory,seen_sources=()):').replace("known={key(r) for r in rows if r['prompt'] in memory}","known={key(r) for r in rows if r['prompt'] in memory} | set(seen_sources)")
ast.parse(s);ast.parse(cs);p.write_text(s,encoding='utf-8');c.write_text(cs,encoding='utf-8')
print(json.dumps({'known_source_ledger':len(keys),'retired_bad_prompts':len(retired),'weights_changed':False}))
