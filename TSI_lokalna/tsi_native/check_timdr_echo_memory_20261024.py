from pathlib import Path
import json,torch
from timdr_echo_memory import EchoMemory
W=Path(__file__).resolve().parent;R=W/'dialogue-evidence-20261024-v2';rows=[]
torch.set_num_threads(1)
for seed in range(32):
 generator=torch.Generator().manual_seed(seed);x=torch.randn(16,generator=generator);y=torch.randn(16,generator=generator)
 memory=EchoMemory(16);memory.observe('person-a','color',x,'Fakt A');memory.observe('person-b','color',y,'Fakt B')
 before=memory.read('person-a','color');version=memory.version
 for _ in range(40):memory.read('person-a','color')
 assert memory.version==version
 assert all(torch.equal(before[key],memory.read('person-a','color')[key]) for key in ('h1','h2'))
 snapshot=memory.begin_answer();memory.observe('person-a','color',y,'Poprawiony fakt A')
 assert memory.version==version and memory.read('person-a','color')['source']=='Fakt A'
 assert snapshot.slots[('person-a','color')]['source']=='Fakt A'
 memory.end_answer(snapshot)
 assert memory.read('person-a','color')['source']=='Poprawiony fakt A'
 assert snapshot.slots[('person-a','color')]['source']=='Fakt A'
 assert memory.read('person-b','color')['source']=='Fakt B'
 v=memory.version;old=memory.read('person-a','color')
 memory.observe('person-a','color',x,'Niepewna informacja','U');memory.observe('person-a','color',x,'Odrzucona informacja','F')
 assert memory.version==v and memory.read('person-a','color')['source']==old['source']
 initial_error=float((memory.read('person-a','color')['h2']-y).norm())
 errors=[]
 for _ in range(20):
  memory.observe('person-a','color',y,'Poprawiony fakt A');errors.append(float((memory.read('person-a','color')['h2']-y).norm()))
 assert errors[-1]<initial_error and errors[-1]<1e-3
 assert memory.read('person-b','color')['source']=='Fakt B'
 rows.append(dict(seed=seed,passed=True,error_before=initial_error,error_after=errors[-1]))
result=dict(sequences=len(rows),passed=sum(r['passed'] for r in rows),method='archived double recurrent traces; frozen answer snapshot; source-scoped slots',
 response_generation_tested=False,deployed=False,weights_changed=False,rows=rows)
(R/'historical-echo-memory-checks.json').write_text(json.dumps(result,indent=2),encoding='utf-8');print(json.dumps({k:v for k,v in result.items() if k!='rows'}))
