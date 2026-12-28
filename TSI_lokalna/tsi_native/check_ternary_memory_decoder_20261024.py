from pathlib import Path
import json,torch
from ternary_memory_decoder import TernaryMemoryDecoder
from ternary_memory_word import pack
torch.set_num_threads(1);torch.manual_seed(241201)
W=Path(__file__).resolve().parent;R=W/'ternary-memory-training-20261024';R.mkdir(exist_ok=True)
d=TernaryMemoryDecoder(context_width=12,vocab=32,width=12,layers=1,heads=2,context=32).eval()
memory=torch.randn(1,8,12);groups=torch.tensor([[0,2,0,0]]);padding=torch.zeros(1,8,dtype=torch.bool)
tags=lambda v:pack(0,dict(actor='T',relation='T',object='T',value=v))
checks=[]
def check(name,value):checks.append(dict(name=name,passed=bool(value)));assert value,name
a=d.condition_memory(memory,tags('T'),groups,padding)
check('zero_projection_is_identity',torch.equal(a,memory))
with torch.no_grad():
 d.truth_projection.weight[:,9]=.3;d.truth_projection.weight[:,10]=-.2;d.truth_projection.weight[:,11]=.1;d.cross_gate.fill_(.2)
a=d.condition_memory(memory,tags('T'),groups,padding);b=d.condition_memory(memory,tags('F'),groups,padding)
check('T_and_F_change_neural_input',not torch.equal(a,b))
mask=torch.tensor([False,True,False,False]*2)
check('only_evidence_tokens_conditioned',torch.equal(a[:,~mask],memory[:,~mask]))
check('source_memory_not_overwritten',torch.equal(memory[:,~mask],a[:,~mask]))
out=d(torch.tensor([[1,2,3]]),a,padding);out.square().mean().backward()
check('projection_receives_gradient',d.truth_projection.weight.grad is not None and bool(d.truth_projection.weight.grad.norm()>0))
for name,word,g in [('reserved_code',3<<8,groups),('missing_source',tags('T'),torch.zeros_like(groups))]:
 try:d.condition_memory(memory,word,g,padding)
 except ValueError:check(name+'_rejected',True)
 else:check(name+'_rejected',False)
result=dict(correct=sum(r['passed'] for r in checks),total=len(checks),checks=checks)
(R/'decoder-checks.json').write_text(json.dumps(result,indent=2),encoding='utf-8');print(json.dumps({k:v for k,v in result.items() if k!='checks'}))
