"""Package an isolated query/context flow using unchanged qualified weights."""
from pathlib import Path
import hashlib,json,shutil,torch
W=Path(__file__).resolve().parent;root=W/'language-foundation-20261024-v1';parent=root/'joint-context-1';R=root/'current-query-memory-1';R.mkdir(exist_ok=True)
assert not (R/'generator-result.json').exists(),'Preserve previous experiment'
record=json.loads((parent/'generator-result.json').read_text(encoding='utf-8'))
path=parent/record['checkpoint'];assert hashlib.sha256(path.read_bytes()).hexdigest()==record['sha256']
cp=torch.load(path,weights_only=True,map_location='cpu')
cp.update(conversation_current_query=True,conversation_role_tokens=False)
target=R/'candidate.pt';torch.save(cp,target)
for name in ('reader.pt','reader-provenance.json'):shutil.copy2(parent/name,R/name)
result=dict(checkpoint=target.name,sha256=hashlib.sha256(target.read_bytes()).hexdigest(),parent_sha256=record['sha256'],
    optimizer_updates=0,weights_changed=False,conversation_current_query=True,default_deployed=False)
(R/'generator-result.json').write_text(json.dumps(result,indent=2),encoding='utf-8')
source=root/'current-turn-alignment-1'
shutil.copy2(source/'fresh-three-turn-probes.json',R/'fresh-three-turn-probes.json')
before=[r for r in json.loads((source/'fresh-three-turn-results.json').read_text(encoding='utf-8'))['rows'] if r['model']=='before'];assert len(before)==8
(R/'fresh-three-turn-results.json').write_text(json.dumps(dict(rows=before),ensure_ascii=False,indent=2),encoding='utf-8')
print(json.dumps(result),flush=True)
