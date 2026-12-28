"""Real SQLite tests: persistence, conflicts, isolation, capacity and concurrent writes."""
from concurrent.futures import ThreadPoolExecutor
from dataclasses import replace
from pathlib import Path
import json
import uuid
from memory_incubator import MemoryIncubator, BufferPolicy

W = Path(__file__).resolve().parent
R = W / 'incubator-20261024-v1' / ('checks-' + uuid.uuid4().hex[:8])
R.mkdir(parents=True)
memory = MemoryIncubator(R / 'memory.sqlite')
checks = []


def check(name, condition):
    assert condition, name
    checks.append(name)


def fact(color):
    source = f'Ola ma {color} plecak.'
    return source, dict(kind='fact', slot='ola-posiada-plecak', value={'color': color}, tokens=['ola', 'plecak', color])


blue, entry = fact('niebieski')
a = memory.observe('owner', blue, [entry])['entries'][0]['id']
check('first_validated_fact_active', memory.status('owner')['counts'] == {'ACTIVE': 1})
check('profile_isolation', not memory.retrieve('other', ['ola', 'plecak']))
check('restart_persistence', MemoryIncubator(R / 'memory.sqlite').retrieve('owner', ['plecak'])[0]['source'] == blue)
memory.observe('owner', blue, [entry])
check('deduplication', memory.status('owner')['capacity']['used_entries'] == 1 and memory.status('owner')['records'][0]['seen'] == 2)
red, entry = fact('czerwony')
b = memory.observe('owner', red, [entry])['entries'][0]['id']
check('conflict_both_versions_retained', memory.status('owner')['counts'] == {'CONFLICT': 2})
check('conflicts_visible_to_retrieval', all(r['state'] == 'CONFLICT' for r in memory.retrieve('owner', ['ola', 'plecak'])))
memory.decide('owner', b, 'approve')
check('explicit_conflict_resolution', memory.status('owner')['counts'] == {'ACTIVE': 1, 'SUPERSEDED': 1})
memory.undo('owner')
check('undo_restores_both_versions', memory.status('owner')['counts'] == {'CONFLICT': 2})
memory.decide('owner', b, 'approve')
memory.decide('owner', b, 'forget')
memory.undo('owner', 2)
check('undo_two_decisions', memory.status('owner')['counts'] == {'CONFLICT': 2})
try:
    memory.decide('other', b, 'approve')
except ValueError:
    check('foreign_profile_cannot_approve', True)
else:
    raise AssertionError('foreign profile modification')
memory.observe('pending', 'Nierozstrzygnięty zapis.', [dict(kind='pending', tokens=['zapis'])])
check('pending_not_used_as_evidence', not memory.retrieve('pending', ['zapis']))
try:
    memory.observe('owner', 'Wymyślona odpowiedź modelu.', [dict(kind='quote')], source_role='assistant')
except ValueError:
    check('model_outputs_never_become_observations', True)
else:
    raise AssertionError('model output entered evidence')
tiny = MemoryIncubator(R / 'capacity.sqlite', BufferPolicy(initial_entries=2, maximum_entries=4,
    initial_text_bytes=512, maximum_text_bytes=8192, reserve_disk_bytes=0, input_lookahead=4))
for i in range(4):
    text = f'Wpis numer {i}.'
    tiny.observe('capacity', text, [dict(kind='quote', tokens=['wpis', str(i)])])
check('entry_capacity_grows', tiny.status('capacity')['capacity']['entries'] == 4)
outcome = tiny.observe('capacity', 'Piąty wpis.', [dict(kind='quote', tokens=['piaty'])])
check('full_buffer_never_overwrites', outcome['status'] == 'capacity_reached' and tiny.status('capacity')['capacity']['used_entries'] == 4)
long_text = 'Źródło ' + 'a' * 1500
tiny.observe('long', long_text, [dict(kind='quote', tokens=['zrodlo'])])
check('capacity_depends_on_input_length', tiny.status('long')['capacity']['text_bytes'] == 8192)
check('full_source_preserved', tiny.export('long')['entries'][0]['source'] == long_text)
memory.clear('pending')
check('clear_is_scoped', memory.status('pending')['capacity']['used_entries'] == 0 and memory.status('owner')['capacity']['used_entries'] == 2)


def write_same(_):
    instance = MemoryIncubator(R / 'concurrent.sqlite')
    return instance.observe('shared', blue, [fact('niebieski')[1]])


with ThreadPoolExecutor(max_workers=4) as pool:
    list(pool.map(write_same, range(16)))
concurrent = MemoryIncubator(R / 'concurrent.sqlite').status('shared')
check('concurrent_writes_deduplicate', concurrent['capacity']['used_entries'] == 1 and concurrent['records'][0]['seen'] == 16)
result = dict(correct=len(checks), total=len(checks), checks=checks)
(R / 'result.json').write_text(json.dumps(result, indent=2), encoding='utf-8')
(W / 'incubator-20261024-v1' / 'latest-checks.json').write_text(json.dumps(dict(folder=R.name, **result), indent=2), encoding='utf-8')
print(json.dumps(result), flush=True)
