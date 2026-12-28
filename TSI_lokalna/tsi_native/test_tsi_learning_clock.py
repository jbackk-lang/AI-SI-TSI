from pathlib import Path
from tempfile import TemporaryDirectory
from types import SimpleNamespace
import sqlite3
from tsi_learning_clock import LearningClock,checkpoint_memory_pair,verify_memory_pair

base={'NOT':dict(correct=10,total=10),'AND':dict(correct=20,total=20)}
c=LearningClock(.00005,base)
good=c.observe(1,1,base)
bad=c.observe(2,2,{'NOT':dict(correct=5,total=10),'AND':dict(correct=5,total=20)})
assert bad['learning_rate']<good['learning_rate']
assert bad['review_fraction']>good['review_fraction'] and not bad['stop']
recovered=c.observe(3,3,base)
assert bad['learning_rate']<recovered['learning_rate']<=c.base_lr
assert recovered['review_fraction']<bad['review_fraction']
assert 0<sum(c.review_next() for _ in range(100))<100
try:c.observe(2,1,base);raise AssertionError('Out of order time accepted')
except ValueError:pass
with TemporaryDirectory() as folder:
    p=Path(folder);checkpoint=p/'working.pt';checkpoint.write_bytes(b'checkpoint-version-1')
    db=sqlite3.connect(p/'live.sqlite');db.execute('CREATE TABLE lesson (text TEXT)');db.execute("INSERT INTO lesson VALUES ('verified lesson')")
    memory=SimpleNamespace(db=db,summary=lambda:dict(verified_training_lessons=1))
    manifest=p/'memory-sync.json'
    checkpoint_memory_pair(checkpoint,memory,['rules-v1'],manifest)
    assert verify_memory_pair(manifest,['rules-v1'])
    checkpoint.write_bytes(b'checkpoint-version-2')
    try:verify_memory_pair(manifest,['rules-v1']);raise AssertionError('Mismatched weights accepted')
    except ValueError:pass
    db.close()
print('PASS: forgetting slows updates and increases separate review; recovery is gradual; out-of-order history and mismatched memory/checkpoint pairs are rejected.')
