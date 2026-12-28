import ast
from pathlib import Path
from compound_curriculum_20261101 import lessons,probes

rows=lessons();checks=probes()
assert len(rows)==192
assert len({r['source'] for r in rows})==192
assert not {r['source'] for r in rows}&{r['source'] for r in checks}
assert len(checks)==8
for i in range(0,8,2):
    assert checks[i]['source'].split('\n')[0]==checks[i+1]['source'].split('\n')[0]
    assert checks[i]['answer']!=checks[i+1]['answer']
for row in rows+checks:
    assert len(row['source'].encode())+3<512
    assert len(row['answer'].encode())+1<144
    assert row['answer'].rstrip('.').casefold() in row['source'].casefold()
    assert '\nA:' in row['source']
ast.parse(Path(__file__).with_name('train_dialogue_foundation_20261101.py').read_text(encoding='utf-8'))
print('192 lessons, 8 held-out role/order probes; distinct actor answers; context and syntax checks passed')
