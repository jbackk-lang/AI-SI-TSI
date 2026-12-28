"""Locate pre-integration checkpoints and measure actual common-weight changes."""
from pathlib import Path
import json,hashlib,torch
W=Path(__file__).resolve().parent;R=W/'pre-logic-rollback-audit-20261024-v1';R.mkdir(exist_ok=True)
torch.set_num_threads(1)
def load(rel):
    p=W/rel;return torch.load(p,weights_only=True,map_location='cpu'),hashlib.sha256(p.read_bytes()).hexdigest()
pre,pre_hash=load('joint-rehearsal-protected-v1/candidate.pt')
first,first_hash=load('logic-teacher-v1/candidate.pt')
math,math_hash=load('math-solver-context-v2/candidate.pt')
operator,operator_hash=load('logic-operator-matrix-v1/candidate.pt')
m=json.loads((W/'MODEL_FOR_NEXT_TESTS.json').read_text(encoding='utf-8'))
latest,latest_hash=load(m['latest_trained']['checkpoint']);current=latest['encoder_checkpoint']
def compare(a,b):
    x=a['weights'];y=b['weights'];shared=sorted(set(x)&set(y));changed=[]
    for k in shared:
        if x[k].shape!=y[k].shape:changed.append(dict(name=k,shape_changed=True));continue
        if not torch.equal(x[k],y[k]):
            changed.append(dict(name=k,shape_changed=False,elements_changed=int((x[k]!=y[k]).sum()),max_difference=float((x[k]-y[k]).abs().max())))
    return dict(shared_tensors=len(shared),shared_parameters=sum(x[k].numel() for k in shared),changed_tensors=len(changed),
        changed=changed,added=sorted(set(y)-set(x)),removed=sorted(set(x)-set(y)),
        before_format=a.get('format'),after_format=b.get('format'))
result=dict(date='2026-10-24',pre_logic_checkpoint=dict(checkpoint='joint-rehearsal-protected-v1/candidate.pt',sha256=pre_hash,format=pre.get('format')),
    first_logic_integration=dict(sha256=first_hash,comparison=compare(pre,first)),
    operator_integration=dict(parent_sha256=math_hash,sha256=operator_hash,comparison=compare(math,operator)),
    current_encoder_vs_pre_logic=compare(pre,current),latest_sha256=latest_hash,
    production_or_registry_modified=False)
(R/'weight-comparison.json').write_text(json.dumps(result,ensure_ascii=False,indent=2),encoding='utf-8')
print(json.dumps(dict(pre_logic_checkpoint=result['pre_logic_checkpoint'],
    comparisons={k:{n:v for n,v in result[k]['comparison'].items() if n!='changed'} for k in ('first_logic_integration','operator_integration')},
    current_encoder_vs_pre_logic={k:v for k,v in result['current_encoder_vs_pre_logic'].items() if k!='changed'}),ensure_ascii=False))
