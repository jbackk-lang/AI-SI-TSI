from pathlib import Path
import hashlib,json,torch
W=Path(__file__).resolve().parent;P=W/'language-foundation-20261024-v1/history-memory-2';R=W/'dialogue-evidence-20261024-v2'
torch.set_num_threads(1)
a=json.loads((P/'generator-result.json').read_text());b=json.loads((R/'result.json').read_text());old=torch.load(P/a['checkpoint'],weights_only=True,map_location='cpu');new=torch.load(R/b['checkpoint'],weights_only=True,map_location='cpu')
assert hashlib.sha256((R/b['checkpoint']).read_bytes()).hexdigest()==b['sha256']
ow=old['encoder_checkpoint']['weights'];nw=new['encoder_checkpoint']['weights']
def changed(before,after,prefix):
 keys=[k for k in before if k.startswith(prefix) and before[k].is_floating_point()]
 diff=[k for k in keys if not torch.equal(before[k],after[k])]
 return dict(tensors=len(diff),l2=sum(float((after[k]-before[k]).square().sum()) for k in diff)**.5)
report=dict(encoder_0=changed(ow,nw,'cores.0.'),encoder_1=changed(ow,nw,'cores.1.'),h512_0=changed(ow,nw,'cores.0.retained.language.expansion_context.'),h512_1=changed(ow,nw,'cores.1.retained.language.expansion_context.'),decoder=changed(old['generator_weights'],new['generator_weights'],''),rules_unchanged=all(torch.equal(ow[r['name']],nw[r['name']]) for r in old['frozen_logic_policy']['parameters']),checkpoint_MB=round((R/b['checkpoint']).stat().st_size/1e6,3))
for key in ('encoder_0','encoder_1','h512_0','h512_1','decoder'):assert report[key]['tensors']>0,key
assert report['rules_unchanged'];(R/'weight-audit.json').write_text(json.dumps(report,indent=2),encoding='utf-8');print(json.dumps(report,indent=2))
