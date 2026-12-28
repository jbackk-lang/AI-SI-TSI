from pathlib import Path
import sqlite3,json
W=Path(__file__).resolve().parent
db=sqlite3.connect(W/'incubator-20261024-v1/preview/candidate-state.sqlite')
rows=db.execute("SELECT session,request,response FROM messages WHERE json_extract(request,'$.text')='Co ma Ola?' ORDER BY id DESC LIMIT 1").fetchall()
for session,request,response in rows:
 value=json.loads(response)
 print(json.dumps({k:value.get(k) for k in ('answer','status','dialogue','memory_incubator','memory_evidence','sources','understanding')},ensure_ascii=False))
 state=db.execute("SELECT value FROM skill_state WHERE session=? AND key='dialogue_v1'",(session,)).fetchone()
 print(json.dumps(dict(dialogue_state=json.loads(state[0]) if state else None),ensure_ascii=False))
