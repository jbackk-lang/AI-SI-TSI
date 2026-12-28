"""One continuing learning head, distinct from the qualified runtime release."""
import json
from pathlib import Path
from .snapshots import SnapshotQueue,_json


def head_run():
    path=Path(__file__).parent/'LEARNING_HEAD.json'
    run=json.loads(path.read_text(encoding='utf-8'))['run'] if path.exists() else 'meaning-8m-controlled-1'
    if Path(run).name!=run:raise ValueError('Invalid learning head')
    return run


def advance(run,parent_run):
    if any(Path(n).name!=n for n in (run,parent_run)):raise ValueError('Local run names required')
    root=Path(__file__).parent;pointer=root/'LEARNING_HEAD.json'
    if pointer.exists() and head_run() not in (run,parent_run):raise RuntimeError('Learning head changed; refusing a second lineage')
    queue=SnapshotQueue(root/'runs'/run/'snapshots');payload=queue.load()
    # Loading verifies the hash before publishing a complete optimizer/RNG state.
    for key in ('optimizer','python_rng','torch_rng','weights'):
        if key not in payload:raise RuntimeError('Incomplete training checkpoint: '+key)
    snapshot=queue.pin('continuing-'+queue.pointers()['latest'])
    state=dict(run=run,parent_run=parent_run,checkpoint=snapshot,step=payload['step'],
        role='continuing training state; correction continues from these weights',
        optimizer_preserved=True,random_state_preserved=True,automatic_rollback=False)
    _json(pointer,state)
    _json(root.parent/'TSI_LEARNING_HEAD.json',dict(state,
        authoritative_pointer='tsi_rebuild_20261028/LEARNING_HEAD.json'))
