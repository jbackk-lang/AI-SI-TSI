"""Repeat lookup only on the unchanged 50,000-entry benchmark database."""
from pathlib import Path
import json,math,shutil,statistics,time
from memory_incubator import MemoryIncubator
W=Path(__file__).resolve().parent;root=W/'incubator-20261024-v1'
previous=json.loads((root/'latest-store-benchmark.json').read_text(encoding='utf-8'))
R=(root/previous['folder']).resolve();assert R.is_relative_to(root.resolve())
memory=MemoryIncubator(R/'memory.sqlite');samples=[]
for repetition in range(60):
 index=(repetition*811)%50000;start=time.perf_counter()
 found=memory.retrieve('performance',[f'czujnik{index}','temperatura'])
 samples.append((time.perf_counter()-start)*1000)
 assert found and found[0]['source'].startswith(f'Czujnik{index} ')
result=dict(rows=50000,samples=60,correct=60,first_lookup_ms=round(samples[0],3),
 median_ms=round(statistics.median(samples[1:]),3),p95_ms=round(sorted(samples[1:])[math.ceil(.95*len(samples[1:]))-1],3),
 maximum_ms=round(max(samples),3),before_median_ms=previous['median_ms'],before_p95_ms=previous['p95_ms'],
 scope='Same database and queries, indexed retrieval only; no morphology/model/HTTP')
(R/'optimized-result.json').write_text(json.dumps(result,indent=2),encoding='utf-8')
(root/'optimized-store-benchmark.json').write_text(json.dumps(dict(folder=R.name,**result),indent=2),encoding='utf-8')
print(json.dumps(result),flush=True)
