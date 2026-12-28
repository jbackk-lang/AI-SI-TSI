"""Measure real indexed lookup with a large synthetic disk buffer."""
from pathlib import Path
import json
import math
import statistics
import time
import uuid
from memory_incubator import MemoryIncubator

W = Path(__file__).resolve().parent
R = W / 'incubator-20261024-v1' / ('benchmark-' + uuid.uuid4().hex[:8])
R.mkdir(parents=True)
memory = MemoryIncubator(R / 'memory.sqlite')
started = time.perf_counter()
for start in range(0, 50000, 64):
    items = []
    for index in range(start, min(start + 64, 50000)):
        text = f'Czujnik{index} ma zapisaną temperaturę pomiaru {index % 40}.'
        items.append(dict(kind='quote', source=text, tokens=[f'czujnik{index}', 'temperatura'],
                          topic=f't{index // 500}', topic_label=f'Pomiary {index // 500}'))
    memory.observe('performance', '\n'.join(r['source'] for r in items), items)
    if start and start % 6400 == 0:
        print(json.dumps(dict(inserted=start)), flush=True)
seed_seconds = time.perf_counter() - started
samples = []
for repetition in range(60):
    index = (repetition * 811) % 50000
    started = time.perf_counter()
    found = memory.retrieve('performance', [f'czujnik{index}', 'temperatura'])
    elapsed = (time.perf_counter() - started) * 1000
    assert found and found[0]['source'].startswith(f'Czujnik{index} ')
    samples.append(elapsed)
large = 'Długi zapis testowy: ' + 'x' * 48000
memory.observe('large_input', large, [dict(kind='quote', tokens=['dlugi', 'zapis'])])
status = memory.status('performance')
result = dict(rows=50000, samples=len(samples), seed_seconds=round(seed_seconds, 3),
    first_lookup_ms=round(samples[0], 3), median_ms=round(statistics.median(samples[1:]), 3),
    p95_ms=round(sorted(samples[1:])[math.ceil(.95 * len(samples[1:])) - 1], 3),
    maximum_ms=round(max(samples), 3), capacity=status['capacity'], topics=len(status['topics']),
    long_input_capacity=memory.status('large_input')['capacity'],
    scope='SQLite indexed retrieval only; excludes morphology, model inference, HTTP and browser rendering')
(R / 'result.json').write_text(json.dumps(result, indent=2), encoding='utf-8')
(W / 'incubator-20261024-v1' / 'latest-store-benchmark.json').write_text(json.dumps(dict(folder=R.name, **result), indent=2), encoding='utf-8')
print(json.dumps(result), flush=True)
