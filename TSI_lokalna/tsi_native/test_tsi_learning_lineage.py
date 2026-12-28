import hashlib,json
from pathlib import Path
from tempfile import TemporaryDirectory
from tsi_learning_lineage import training_head,publish_training_head
with TemporaryDirectory() as folder:
    root=Path(folder);base=root/'base.pt';base.write_bytes(b'base')
    (root/'TSI_CLEAN_ACTIVE.json').write_text(json.dumps(dict(checkpoint='base.pt',sha256=hashlib.sha256(base.read_bytes()).hexdigest())),encoding='utf-8')
    assert training_head(root)[0]==base.resolve()
    working=root/'working.pt';working.write_bytes(b'learned-next-48-updates')
    publish_training_head(root,working,base,'sentence_foundation',48)
    assert training_head(root)[0]==working.resolve()
    working.write_bytes(b'learned-next-80-updates')
    publish_training_head(root,working,base,'sentence_foundation',80)
    assert training_head(root)[1]['step']==80
    working.write_bytes(b'changed')
    try:training_head(root);raise AssertionError('Silently returned old weights')
    except ValueError:pass
print('PASS: continuation chooses latest learned weights; recovery copy is not silently substituted; corrupted current version raises an error.')
