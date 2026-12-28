"""Verify saved encoder updates and the exact invariance of frozen rules."""
import argparse,hashlib,json,torch
from pathlib import Path
W=Path(__file__).resolve().parent
parser=argparse.ArgumentParser();parser.add_argument('--checkpoint');parser.add_argument('--run-dir',choices=['joint-context-1','joint-context-2','current-turn-alignment-1','turn-role-alignment-1','turn-role-alignment-2','history-memory-2'],default='joint-context-1');args=parser.parse_args();torch.set_num_threads(1)
R=W/'language-foundation-20261024-v1'/args.run_dir
if args.checkpoint:
    path=(R/args.checkpoint).resolve();assert path.is_relative_to(R.resolve())
elif (R/'generator-result.json').exists():
    record=json.loads((R/'generator-result.json').read_text(encoding='utf-8'));path=R/record['checkpoint']
else:
    paths=list(R.glob('step-*.pt'));assert paths,'No trained checkpoint yet'
    path=max(paths,key=lambda p:int(p.stem.split('-')[-1]))
candidate=torch.load(path,weights_only=True,map_location='cpu')
parent_path=W/'language-foundation-20261024-v1'/('run-2/step-50.pt' if args.run_dir=='joint-context-1' else 'joint-context-1/step-10.pt')
if args.run_dir=='history-memory-2':parent_path=W/'language-foundation-20261024-v1/current-query-memory-1/candidate.pt'
parent=torch.load(parent_path,weights_only=True,map_location='cpu')
a=parent['encoder_checkpoint']['weights'];b=candidate['encoder_checkpoint']['weights']
def changes(prefix):
    names=[k for k in a if k.startswith(prefix) and a[k].is_floating_point()]
    changed=[k for k in names if not torch.equal(a[k],b[k])]
    return dict(changed_tensors=len(changed),l2=sum(float((b[k]-a[k]).square().sum()) for k in changed)**.5)
rules=parent['frozen_logic_policy']['parameters']
report=dict(checkpoint=path.name,sha256=hashlib.sha256(path.read_bytes()).hexdigest(),
    encoder_0=changes('cores.0.'),encoder_1=changes('cores.1.'),
    encoder_0_h512=changes('cores.0.retained.language.expansion_context.'),
    encoder_1_h512=changes('cores.1.retained.language.expansion_context.'),
    frozen_rule_count=len(rules),frozen_rules_unchanged=all(torch.equal(a[r['name']],b[r['name']]) for r in rules))
for key in ('encoder_0','encoder_1','encoder_0_h512','encoder_1_h512'):
    if path.stem=='seed':assert report[key]['changed_tensors']==0,key
    else:assert report[key]['changed_tensors']>0,key
assert report['frozen_rules_unchanged']
(R/f'weight-update-{path.stem}.json').write_text(json.dumps(report,indent=2),encoding='utf-8')
print(json.dumps(report),flush=True)
