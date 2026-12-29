"""Audit updated H512 tensors and correct inherited frozen-parent metadata."""
from pathlib import Path
import hashlib,json,sys,torch
torch.set_num_threads(1)
W=Path(__file__).resolve().parent;OUT=W/('unfrozen-h512-wave-resume-v1' if '--resume' in sys.argv else 'unfrozen-h512-wave-v1')
if (OUT/'checkpoint-audit.json').exists():raise RuntimeError('Preserve completed audit')
done=json.loads((OUT/'TRAINING_DONE.json').read_text(encoding='utf-8'))
original=torch.load(W/'source-balance-v1/model.pt',weights_only=True)
records=[]
for filename in ['control.pt','wave.pt','control-last.pt','wave-last.pt']:
    path=OUT/filename
    if not path.exists():continue
    checkpoint=torch.load(path,weights_only=True)
    changed=[key for key,value in checkpoint['weights'].items() if not torch.equal(value,original['weights'][key])]
    memory_changes=[key for key in changed if key.startswith('retained.language.expansion_context.')]
    other_changes=[key for key in changed if key.startswith('retained.') and key not in memory_changes]
    assert not other_changes
    digest=hashlib.sha256()
    for key,value in sorted(checkpoint['weights'].items()):
        if key.startswith('retained.'):
            digest.update(key.encode());digest.update(value.detach().cpu().numpy().tobytes())
    checkpoint['retained_initial_artifact_sha256']=checkpoint.pop('retained_sha256',original.get('retained_sha256'))
    checkpoint['retained_state_sha256']=digest.hexdigest()
    checkpoint['retained_h512_updated']=bool(memory_changes)
    checkpoint['initial_checkpoint_sha256']=done['source_sha256']
    checkpoint['initial_checkpoint_step']=original['step']
    checkpoint['training_arm']='wave' if filename.startswith('wave') else 'control'
    checkpoint['step']=done['steps'] if '-last' in filename else done['selected'][checkpoint['training_arm']]
    checkpoint['h512_learning_rate']=.00001
    torch.save(checkpoint,path)
    records.append({'file':filename,'sha256':hashlib.sha256(path.read_bytes()).hexdigest(),'step':checkpoint['step'],'h512_changed_tensors':len(memory_changes),'other_retained_changed_tensors':len(other_changes),'decoder_changed_tensors':sum(k.startswith('base.') for k in changed),'retained_state_sha256':digest.hexdigest()})
assert hashlib.sha256((W/'source-balance-v1/model.pt').read_bytes()).hexdigest()==done['source_sha256']
(OUT/'checkpoint-audit.json').write_text(json.dumps({'initial_checkpoint_unchanged':True,'checkpoints':records,'metadata_note':'Initial parent artifact hash is provenance. Actual updated retained-state hash is recorded separately.'},indent=2),encoding='utf-8')
print(json.dumps(records),flush=True)
