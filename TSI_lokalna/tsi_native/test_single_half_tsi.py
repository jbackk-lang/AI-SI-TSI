from pathlib import Path
import sys,json,itertools,time
import torch
torch.set_num_threads(1)
W=Path(__file__).resolve().parent
root=Path((str(__import__('pathlib').Path(__file__).resolve().parents[1] / 'tsi_general/integrated_math')))
sys.path.insert(0,str(root))
from tsi_shared.dual_task_runtime import restore
cp=torch.load(root/'tsi_shared/artifacts/shared_evidence/model.pt',weights_only=True,map_location='cpu')
model=restore(cp)
types=list(itertools.product([0.,1.],[0.,1.],[0.,1.]))
rows=[[a,b,p,1-p] for a,b,p in types]
matrices=[];expected=[]
for flags in itertools.product([False,True],repeat=8):
    matrix=[row if enabled else [0.,0.,0.,0.] for row,enabled in zip(rows,flags)]
    signs={bool(row[2]) for row,enabled in zip(rows,flags) if enabled and row[0]==row[1]==1}
    expected.append(0 if signs=={True} else 1 if signs=={False} else 3 if len(signs)==2 else 2)
    matrices.append(matrix)
x=torch.tensor(matrices);y=torch.tensor(expected)
counts=[0,0]
def count(i):
    def hook(*args):counts[i]+=1
    return hook
hooks=[core.base.blocks.register_forward_hook(count(i)) for i,core in enumerate(model.source.cores)]
with torch.inference_mode():
    model.active_cores=(1,2);both=model(x)['evidence_logits'].argmax(-1)
    counts[:]=[0,0];model.active_cores=(2,);model.source.coupling_enabled=False
    single_output=model(x);single=single_output['evidence_logits'].argmax(-1)
assert counts[0]==0 and counts[1]>0,counts
assert single_output['active_cores']==[2]
assert torch.isfinite(single_output['evidence_logits']).all()
result={'total':len(y),'dual_neural_correct':int((both==y).sum()),'single_half_neural_correct':int((single==y).sum()),'disabled_half_forward_calls':counts[0],'active_half_forward_calls':counts[1],'active_cores':single_output['active_cores'],'scope':'Exhaustive typed binary operator basis, not free conversation.','free_language_generator_changed':False}
(W/'single-half-test-20261023.json').write_text(json.dumps(result,indent=2),encoding='utf-8')
print(json.dumps(result),flush=True)
