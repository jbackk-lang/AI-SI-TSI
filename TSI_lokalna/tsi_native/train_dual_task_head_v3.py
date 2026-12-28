from pathlib import Path
import sys,json,time,torch,itertools,hashlib
from torch.nn import functional as F
W=Path(__file__).resolve().parent
sys.path.insert(0,(str(__import__('pathlib').Path(__file__).resolve().parents[1] / 'tsi_general')))
from joint_core import restore_joint
from dual_task_head import DualTaskHead
from dual_task_head_v3 import DualTaskHeadV3
torch.set_num_threads(2);torch.manual_seed(202610226)
O=W/'dual-task-head-v3-2026-10-22';O.mkdir(exist_ok=True)
if (O/'protocol.json').exists():raise RuntimeError('Preserve completed experiments')
old=torch.load(W/'dual-task-head-v2-2026-10-22/candidate.pt',weights_only=True,map_location='cpu')
model=DualTaskHeadV3(restore_joint(old['base_checkpoint']));model.load_state_dict(old['weights'])
for name,p in model.named_parameters():p.requires_grad_(name.startswith(('rows.','pool.','reason.')))
types=[(a,b,int(p),int(not p)) for a,b,p in itertools.product((0,1),repeat=3)]
basis=[];labels=[]
for bits in itertools.product((0,1),repeat=8):
    rows=[r for r,v in zip(types,bits) if v];signs={r[2] for r in rows if r[0] and r[1]}
    labels.append(0 if signs=={1} else 1 if signs=={0} else 3 if len(signs)==2 else 2)
    basis.append(rows or [(0,0,0,0)])
x=torch.zeros(256,8,4)
for i,r in enumerate(basis):x[i,:len(r)]=torch.tensor(r)
y=torch.tensor(labels);canonical,padding=model.canonical(x)
# Both frozen backbones are actually evaluated; cache constant training features only.
with torch.no_grad():
    model.eval();features=[]
    for i in range(0,256,32):features.append(DualTaskHead.forward(model,canonical[i:i+32],padding[i:i+32])['h'][:,0].detach().clone())
    global_h=torch.cat(features)
protocol={'scope':'All 256 possible sets of eight valid binary query-aligned evidence row types; trained exhaustive operator basis, not blind cases','training_basis':256,'inference':'Learned neural classification after order/duplicate canonicalization; no truth-rule solver at inference','base_cores_frozen':True,'active_cores':[1,2],'trainable_parameters':sum(p.numel() for p in model.parameters() if p.requires_grad),'test_used_for_training':False,'qualification':'Separate historical application cases plus transformation invariance','deployed':False}
(O/'protocol.json').write_text(json.dumps(protocol,indent=2),encoding='utf-8');print(json.dumps(protocol),flush=True)
def logits(idx):
    rows=model.rows(canonical[idx])*(~padding[idx])[:,:,None]
    return model.reason(global_h[idx]+model.pool(rows.sum(1)))
opt=torch.optim.AdamW([p for p in model.parameters() if p.requires_grad],lr=.002,weight_decay=.0001)
history=[];start=time.monotonic()
for step in range(1,4001):
    model.train();idx=torch.randint(256,(64,));v=F.cross_entropy(logits(idx),y[idx])
    opt.zero_grad(set_to_none=True);v.backward();torch.nn.utils.clip_grad_norm_(model.parameters(),1,error_if_nonfinite=True);opt.step()
    if step%100==0:
        model.eval()
        with torch.no_grad():
            out=logits(torch.arange(256));correct=int((out.argmax(-1)==y).sum());margin=float((out.gather(1,y[:,None])[:,0]-out.masked_fill(F.one_hot(y,4).bool(),-1e9).max(-1).values).min())
        row={'step':step,'basis_correct':correct,'basis_total':256,'minimum_margin':margin,'seconds':round(time.monotonic()-start,1)};history.append(row);print(json.dumps(row),flush=True)
        if correct==256 and margin>=6:break
        if time.monotonic()-start>180:break
model.eval();state=model.state_dict();base={k:v for k,v in old['base_checkpoint'].items() if k!='weights'}
torch.save({'format':'tsi_dual_task_matrix_v3','base_checkpoint':base,'weights':state,'step':step},O/'candidate.pt')
with torch.inference_mode():
    actual=model(x)['evidence_logits'];actual_correct=int((actual.argmax(-1)==y).sum())
    perm=x[:,torch.randperm(8)];duplicates=torch.cat((x,x,x),1)
    order_error=float((actual-model(perm)['evidence_logits']).abs().max());duplicate_error=float((actual-model(duplicates)['evidence_logits']).abs().max())
report={'protocol':protocol,'steps':step,'basis_correct':actual_correct,'basis_total':256,'minimum_margin':margin,'order_max_logit_difference':order_error,'duplicates_max_logit_difference':duplicate_error,'history':history,'source_weights_unchanged':all(torch.equal(v,old['base_checkpoint']['weights'][k]) for k,v in model.source.state_dict().items()),'parameters':sum(p.numel() for p in model.parameters()),'checkpoint_bytes':(O/'candidate.pt').stat().st_size,'deployed':False}
(O/'report.json').write_text(json.dumps(report,indent=2),encoding='utf-8');print(json.dumps({k:v for k,v in report.items() if k not in ('protocol','history')}),flush=True)
