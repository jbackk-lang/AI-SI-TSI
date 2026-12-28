from pathlib import Path
import shutil,datetime,ast
root=Path((str(__import__('pathlib').Path(__file__).resolve().parents[1] / 'tsi_general/training/web_learning_loop')));p=root/'web_learning_loop.py';s=p.read_text(encoding='utf-8')
backup=root/'snapshots'/('strict-memory-'+datetime.datetime.now().strftime('%Y%m%d-%H%M%S'));backup.mkdir(parents=True);shutil.copy2(p,backup/p.name)
shutil.copy2(Path(__file__).with_name('memory_guard.py'),root/'memory_guard.py')
if 'from memory_guard import inspect_memory' not in s:s=s.replace('from source_quality import definition, audit_rows','from source_quality import definition, audit_rows\nfrom memory_guard import inspect_memory')
s=s.replace("r['error']>.10", "r['error']>0")
s=s.replace("guard=all(r['error']<=.10 for r in after if r['prompt'] in memory)","memory_check=inspect_memory(after,memory)\n        guard=memory_check['passed']")
s=s.replace("report={'cycle':cycle,**result,", "report={'cycle':cycle,'memory_check':memory_check,**result,")
assert "guard=memory_check['passed']" in s
ast.parse(s);p.write_text(s,encoding='utf-8');print('Strict per-response retention guard installed; weights unchanged')
