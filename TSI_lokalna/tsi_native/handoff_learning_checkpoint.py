"""Seed user's learning loop from the latest memory-protected continuation."""
from pathlib import Path
import json,time,hashlib,io,sys
import torch,msvcrt
from learning_versions import ensure_history,record_version,atomic_json
W=Path(__file__).resolve().parent
S=W/'open-dialogue-2026-10-21/memory-rehearsal-2026-10-22-v1'
D=Path((str(__import__('pathlib').Path(__file__).resolve().parents[1] / 'tsi_general/training/web_learning_loop')))
lock=(D/'learning.lock').open('a+b');lock.seek(0);lock.write(b'0');lock.flush();lock.seek(0)
try:msvcrt.locking(lock.fileno(),msvcrt.LK_NBLCK,1)
except OSError:raise SystemExit('User learning loop is running; not replacing its weights.')
for _ in range(10):
    state=json.loads((S/'status.json').read_text(encoding='utf-8'))
    payload=(S/'candidate.pt').read_bytes();cp=torch.load(io.BytesIO(payload),weights_only=True,map_location='cpu')
    if cp.get('window')==state.get('window',state.get('windows')):break
    time.sleep(.2)
else:raise RuntimeError('Could not obtain a consistent checkpoint')
if not state.get('last_outputs'):
    state['last_outputs']=json.loads((S/'report.json').read_text(encoding='utf-8'))['final_outputs']
protected=json.loads((W/'open-dialogue-2026-10-21/repair-curriculum-2026-10-22-v1/memory-control/snapshot.json').read_text(encoding='utf-8'))['mastered']
assert all(r['error']<=.10 for r in state['last_outputs'] if r['prompt'] in protected)
memory={r['prompt']:r['expected'] for r in state['last_outputs'] if r['error']==0 or r['prompt'] in protected}
old=json.loads((D/'memory.json').read_text(encoding='utf-8')) if (D/'memory.json').exists() else {}
if old and not set(old).issubset(memory):raise RuntimeError('User loop has additional learned memory; not replacing it.')
ensure_history(D,old)
(D/'handoff.tmp').write_bytes(payload);(D/'handoff.tmp').replace(D/'accepted.pt')
atomic_json(D/'memory.json',memory);record_version(D,memory,'przekazanie')
report={'source':'memory-rehearsal continuation after rollback','window':state.get('window',state.get('windows')),'mastered_teaching_examples':state['mastered_teaching_examples'],'protected_memory_entries':len(memory),'checkpoint_sha256':hashlib.sha256(payload).hexdigest(),'main_chat_model_changed':False,'ready_for_user_learning_loop':True}
atomic_json(D/'handoff.json',report);print(json.dumps(report,ensure_ascii=False))
