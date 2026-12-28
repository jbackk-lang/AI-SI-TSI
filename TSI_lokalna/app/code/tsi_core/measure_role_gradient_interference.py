from pathlib import Path
import torch,json,hashlib
from system import TSISystem
from semantic_pointer_training import semantic_pointer_loss
ROOT=Path(__file__).parent;OUT=ROOT.parents[1]/'outputs/TSI_ROLE_GRADIENTY_TRENING.json'
if OUT.exists():raise RuntimeError('Existing result inspect no duplicate')
path=ROOT/'artifacts/composition_contract_v2_training/protected/step_50.pt';sha=hashlib.sha256(path.read_bytes()).hexdigest();torch.set_num_threads(1);m=TSISystem(path).language
for n,v in m.named_parameters():v.requires_grad_(n.startswith('expansion_context.'))
params=[v for v in m.parameters() if v.requires_grad];schedule=torch.load(ROOT/'artifacts/composition_contract_v2_training/schedule.pt',weights_only=True)['batches'];results=[]
for index in [0,9,19,29,39,49]:
 rows=schedule[index];o,p,t=m([r['text'] for r in rows]);mask1=torch.tensor([[True,False] for r in rows]);mask2=torch.tensor([[False,r['operator'] not in [0,6]] for r in rows]);losses=[torch.nn.functional.cross_entropy(o,torch.tensor([r['operator'] for r in rows])),semantic_pointer_loss(p,t,rows,mask1),semantic_pointer_loss(p,t,rows,mask2)];grads=[]
 for loss in losses:
  gs=torch.autograd.grad(loss,params,retain_graph=True);g=torch.cat([x.reshape(-1) for x in gs]);assert torch.isfinite(g).all();grads.append(g)
 entry=dict(batch_index=index,losses=[float(x.detach()) for x in losses],norms=[float(x.norm()) for x in grads],cosines={})
 for a,b,label in [(0,1,'OP_ARG1'),(0,2,'OP_ARG2'),(1,2,'ARG1_ARG2')]:entry['cosines'][label]=float(torch.dot(grads[a],grads[b])/(grads[a].norm()*grads[b].norm()).clamp_min(1e-12))
 results.append(entry)
assert hashlib.sha256(path.read_bytes()).hexdigest()==sha
report=dict(scope='READONLY local loss-gradient geometry on6preselected savedTRAINbatches atsamefinalcheckpoint. No updates/testgold; negativecosine local first-order conflict, notproofcapacity/topology/benefitindependentbranches.',checkpoint_sha=sha,results=results,negative_pairs=sum(v<0 for x in results for v in x['cosines'].values()))
OUT.write_text(json.dumps(report,indent=2),encoding='utf-8');print(json.dumps(report),flush=True)
