"""Audit current schema matrices, immutable truth tables and saved learned operators."""
from pathlib import Path
import json,hashlib,torch
from torch import nn
from research_model_runtime import load_research_runtime
from logic_operator_joint import OPS,STATES,operator_vector,LogicOperatorJoint
from frozen_gate_reference import TABLES
W=Path(__file__).resolve().parent;R=W/'consolidation-20261024-v1'
torch.set_num_threads(1)
runtime,guard,info=load_research_runtime('latest_trained')
m=json.loads((W/'MODEL_FOR_NEXT_TESTS.json').read_text(encoding='utf-8'))
accepted=torch.load(W/m['accepted']['checkpoint'],weights_only=True,map_location='cpu')['encoder_checkpoint']['weights']
old_path=W/'joint-rehearsal-protected-v1/candidate.pt'
old=torch.load(old_path,weights_only=True,map_location='cpu')['weights']
matrices=[];schema_checks=[]
for name,value in runtime.encoders.named_parameters():
    if '.matrix_schema.' not in name and not name.startswith('logic_'):continue
    a=value.detach();b=accepted[name]
    row=dict(name=name,shape=list(a.shape),finite=bool(torch.isfinite(a).all()),
        frozen=not value.requires_grad,same_as_accepted=bool(torch.equal(a,b)),
        sha256=hashlib.sha256(a.contiguous().numpy().tobytes()).hexdigest())
    if name in old:
        v=old[name];row.update(same_as_older=bool(torch.equal(a,v)),max_difference_older=float((a-v).abs().max()))
    matrices.append(row)
for i,core in enumerate(runtime.encoders.cores):
    schema=core.retained.evidence.matrix_schema;prefix=f'cores.{i}.retained.evidence.matrix_schema.'
    current=schema.input_matrix.weight.detach().clone();previous=old[prefix+'input_matrix.weight'];c=len(schema.columns)
    changed_flags=int(((current[:,:c+3]>=.5)!=(previous[:,:c+3]>=.5)).sum())
    transition=schema.transition.weight.detach();previous_transition=old[prefix+'transition.weight']
    transition_changed=int((transition.argmax(0)!=previous_transition.argmax(0)).sum())
    words=list(schema.words);tested=0
    # Only mutate this separately loaded audit model; never save audited weights.
    before=[]
    for start in range(0,len(words),256):before.extend(schema.read(words[start:start+256])[1]);tested+=len(words[start:start+256])
    with torch.no_grad():schema.input_matrix.weight.copy_(previous)
    after=[]
    for start in range(0,len(words),256):after.extend(schema.read(words[start:start+256])[1])
    with torch.no_grad():schema.input_matrix.weight.copy_(current)
    schema_checks.append(dict(encoder=i+1,lexical_words_tested=tested,
        boolean_flags_different_from_older=changed_flags,transition_columns_changed=transition_changed,
        word_state_outputs_different=sum(a!=b for a,b in zip(before,after)),
        stable_reader_installed=bool(getattr(schema,'_stable_readout_installed',False))))
guard.verify()
class OperatorOnly(nn.Module):
    answer_logic=LogicOperatorJoint.answer_logic
    def __init__(self,weights):
        super().__init__();self.logic_operator=nn.Sequential(nn.Linear(11,32),nn.Tanh(),nn.Linear(32,3))
        self.logic_operator.load_state_dict({k.removeprefix('logic_operator.'):v for k,v in weights.items() if k.startswith('logic_operator.')})
legacy_path=W/'logic-operator-matrix-v1/candidate.pt'
legacy=torch.load(legacy_path,weights_only=True,map_location='cpu');operator=OperatorOnly(legacy['weights']).eval()
operator_results=[]
with torch.inference_mode():
    for op in OPS:
        for a in STATES:
            for b in ([None] if op=='NOT' else STATES):
                expected=TABLES['XNOR' if op=='EQUIV' else op][STATES.index(a)][0 if b is None else STATES.index(b)]
                scores=operator.logic_operator(operator_vector(op,a,b));actual=STATES[int(scores.argmax())]
                operator_results.append(dict(operator=op,left=a,right=b,expected=expected,generated=actual,correct=actual==expected))
operator_weights=operator.logic_operator.state_dict()
compositions=[]
for filename in ('earlier_compositions.json','fresh_nested.json'):
    cases=json.loads((legacy_path.parent/filename).read_text(encoding='utf-8'));out=[]
    for row in cases:
        actual=operator.answer_logic('Oceń: '+row['expression']+'.')['text']
        out.append(dict(expression=row['expression'],expected=row['answer'],generated=actual,correct=actual==row['answer']))
    compositions.append(dict(dataset=filename,correct=sum(r['correct'] for r in out),total=len(out),rows=out))
active_logic_names=[n for n,p in runtime.encoders.named_parameters() if n.startswith('logic_')]
result=dict(date='2026-10-24',checkpoint_sha256=info['loaded_sha256'],matrices=matrices,
    schema_checks=schema_checks,active_separate_logic_parameter_names=active_logic_names,
    active_encoder_class=type(runtime.encoders).__name__,
    learned_operator=dict(checkpoint_sha256=hashlib.sha256(legacy_path.read_bytes()).hexdigest(),
        parameters=sum(p.numel() for p in operator.parameters()),
        finite=all(bool(torch.isfinite(v).all()) for v in operator_weights.values()),
        correct=sum(r['correct'] for r in operator_results),total=len(operator_results),rows=operator_results,
        compositions=compositions,
        invoked_by_current_direct_decoder=False),
    scope='Current matrices compared with saved baselines; separate saved learned operator tested independently. No production weights changed.')
(R/'logic-matrices-audit.json').write_text(json.dumps(result,ensure_ascii=False,indent=2),encoding='utf-8')
print(json.dumps({k:v for k,v in result.items() if k!='learned_operator'},ensure_ascii=False))
print(json.dumps({k:v for k,v in result['learned_operator'].items() if k not in ('rows','compositions')}))
print(json.dumps([{k:v for k,v in d.items() if k!='rows'} for d in compositions]))
