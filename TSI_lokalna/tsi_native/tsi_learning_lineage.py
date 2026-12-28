"""One current training lineage; verified snapshots remain recovery copies."""
import hashlib,json
from pathlib import Path

def _checked(root,record):
    path=(root/record['checkpoint']).resolve()
    if not path.is_relative_to(root.resolve()):raise ValueError('Checkpoint outside training root')
    if hashlib.sha256(path.read_bytes()).hexdigest()!=record['sha256']:raise ValueError('Current training checkpoint changed; do not fall back silently')
    return path

def training_head(root):
    root=Path(root)
    pointer=root/'TSI_LEARNING_HEAD.json'
    if not pointer.exists():pointer=root/'TSI_CLEAN_ACTIVE.json'
    record=json.loads(pointer.read_text(encoding='utf-8-sig'))
    return _checked(root,record),record

def publish_training_head(root,checkpoint,parent,stage,step):
    root=Path(root).resolve();checkpoint=Path(checkpoint).resolve();parent=Path(parent).resolve()
    if not checkpoint.is_relative_to(root) or not parent.is_relative_to(root):raise ValueError('Training lineage must stay in its root')
    pointer=root/'TSI_LEARNING_HEAD.json'
    raw=json.loads(pointer.read_text(encoding='utf-8-sig')) if pointer.exists() else None
    current=(root/raw['checkpoint']).resolve() if raw else training_head(root)[0]
    if current==checkpoint:
        # The current writer atomically replaced its own checkpoint first.
        # Check ownership/parent here; readers still require the new checksum.
        if (root/raw['parent_checkpoint']).resolve()!=parent or raw['parent_sha256']!=hashlib.sha256(parent.read_bytes()).hexdigest() or step<raw['step']:
            raise ValueError('Current checkpoint writer does not match its recorded parent')
    elif raw:_checked(root,raw)
    if current not in (parent,checkpoint):raise ValueError('Another training branch has advanced; do not overwrite it')
    value=dict(checkpoint=str(checkpoint.relative_to(root)),sha256=hashlib.sha256(checkpoint.read_bytes()).hexdigest(),
        parent_checkpoint=str(parent.relative_to(root)),parent_sha256=hashlib.sha256(parent.read_bytes()).hexdigest(),
        stage=stage,step=step,role='current continuing training weights',automatic_fallback=False)
    temporary=root/'TSI_LEARNING_HEAD.tmp.json'
    temporary.write_text(json.dumps(value,ensure_ascii=False,indent=2),encoding='utf-8')
    temporary.replace(root/'TSI_LEARNING_HEAD.json')
    return value
