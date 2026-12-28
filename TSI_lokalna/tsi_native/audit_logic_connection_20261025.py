"""Trace actual module use without training or moving any deployed weights."""
from pathlib import Path
import hashlib,itertools,json,torch
from ternary_readout_decoder import restore_readout
from learned_logic_kernel import LogicOperatorJoint,STATES,operator_vector
from integrated_logic_runtime import IntegratedLogicRuntime
from logical_rehearsal_cases import gate
from ternary_memory_word import pack,unpack,FIELDS
from logic_reference import resolve,evaluate_claim
W=Path(__file__).resolve().parent;R=W/'refusal-audit-20261025';APP=Path((str(__import__('pathlib').Path(__file__).resolve().parents[1] / 'tsi_general')))
torch.set_num_threads(2);path=W/'source-readout-rehearsal-20261025/candidate.pt';cp=torch.load(path,map_location='cpu',weights_only=True)
runtime,guard=restore_readout(cp);blob=APP/'artifacts/learned_logic/operators.pt';weights=torch.load(blob,map_location='cpu',weights_only=True)
model=LogicOperatorJoint().eval();model.load_state_dict(weights,strict=True)
checks=[]
for op in ('BUF','NOT','AND','OR','NAND','NOR','XOR','XNOR','IMPLIES'):
 for operands in itertools.product(STATES,repeat=1 if op in ('BUF','NOT') else 2):
  expr=f'{op} {operands[0]}' if len(operands)==1 else f'{operands[0]} {op} {operands[1]}'
  expected=gate(op,*operands);actual=model.answer_logic(expr)['text'];assert actual==expected,(expr,actual,expected);checks.append(expr)
roundtrips=[]
for states in itertools.product(STATES,repeat=4):
 word=pack(0,dict(zip(FIELDS,states)));decoded=unpack(word)
 assert tuple(getattr(decoded,f) for f in FIELDS)==states
 roundtrips.append(states)
counts={'decoder':0,'outer_encoder':0};logic_modules=[name for name,_ in runtime.encoders.named_modules() if name.startswith('logic_')]
def hook(name):
 def count(*args):counts[name]+=1
 return count
handles=[runtime.decoder.register_forward_hook(hook('decoder')),runtime.encoders.register_forward_hook(hook('outer_encoder'))]
for name,module in runtime.encoders.named_modules():
 if name.startswith('logic_'):
  counts[name]=0;handles.append(module.register_forward_hook(hook(name)))
prompt='Oblicz w logice trójstanowej: NOT U'
raw=runtime.answer(prompt,max_new_tokens=32);raw_counts=dict(counts)
for name in counts:counts[name]=0
integrated=IntegratedLogicRuntime(runtime,weights);connected=integrated.answer(prompt,max_new_tokens=32);connected_counts=dict(counts)
for handle in handles:handle.remove()
frame=dict(facts=[dict(kind='color',owner='Kuby',value='czerwony'),dict(kind='color',owner='Kuby',value='niebieski')],query=dict(kind='color',owner='Kuby'))
conflict=resolve(frame);claim=evaluate_claim(frame,'czerwony')
guard.verify()
result=dict(logic_model_sha256=hashlib.sha256(blob.read_bytes()).hexdigest(),formal_truth_table_correct=len(checks),formal_truth_table_total=len(checks),
 packed_roundtrips=len(roundtrips),class_order=list(STATES),packed_codes={'T':2,'F':1,'U':0},
 encoder_format=cp['encoder_checkpoint']['format'],attached_logic_module_names=logic_modules,
 raw=dict(answer=raw['text'],module_calls=raw_counts),connected=dict(answer=connected['text'],path=connected.get('answer_path'),module_calls=connected_counts),
 conflict_resolution=conflict,claim_truth_and_consistency=claim,
 observations=['Raw decoder path does not call the outer encoder forward or its logical-answer interface.',
 'Integrated logic route is explicit; normal language falls through to raw generation.',
 'Truth, evidence consistency and rejected-memory status must not share an untyped F label.'],training=False,production_weights_changed=False)
(R/'logic-connection.json').write_text(json.dumps(result,ensure_ascii=False,indent=2),encoding='utf-8');print(json.dumps(result,ensure_ascii=False),flush=True)
