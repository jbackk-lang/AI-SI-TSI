from pathlib import Path
import sys,json,torch,random,time,copy,hashlib
from torch.nn import functional as F
W=Path(__file__).resolve().parent
sys.path.insert(0,(str(__import__('pathlib').Path(__file__).resolve().parents[1] / 'tsi_general')))
from joint_core import restore_joint
from dual_task_head_v2 import DualTaskHeadV2 as DualTaskHead
torch.set_num_threads(2);torch.manual_seed(202610225);rng=random.Random(202610225)
O=W/'dual-task-head-v2-2026-10-22';O.mkdir(exist_ok=True)
if (O/'protocol.json').exists():raise RuntimeError('Preserve existing run')
basepath=W/'joint-rehearsal-protected-v1/candidate.pt';base=torch.load(basepath,weights_only=True,map_location='cpu')
model=DualTaskHead(restore_joint(base))
dataset=Path((str(__import__('pathlib').Path(__file__).resolve().parents[1] / 'tsi_general/training/shared-evidence-2026-10-20/data.json')))
d=json.loads(dataset.read_text(encoding='utf-8'))
def pack(r):
    q=r['query'];rows=[[float((f['entity'],f['scope'])==(q['entity'],q['scope'])),float((f['relation'],f['value'])==(q['relation'],q['value'])),float(f['positive']),float(not f['positive'])] for f in r['facts']]
    return rows or [[0.,0.,0.,0.]],r['label']
data={s:[pack(r) for r in rows] for s,rows in d.items()}
def batch(rows):
    n=max(len(r[0]) for r in rows);x=torch.zeros(len(rows),n,4);padding=torch.ones(len(rows),n,dtype=torch.bool)
    for i,(a,y) in enumerate(rows):x[i,:len(a)]=torch.tensor(a);padding[i,:len(a)]=False
    return x,padding,torch.tensor([r[1] for r in rows])
@torch.inference_mode()
def evaluate(rows):
    model.eval();correct=0;loss=0
    for i in range(0,len(rows),32):
        part=rows[i:i+32];x,p,y=batch(part);logits=model(x,p)['evidence_logits'];correct+=int((logits.argmax(-1)==y).sum());loss+=float(F.cross_entropy(logits,y))*len(part)
    return {'correct':correct,'total':len(rows),'nll':loss/len(rows)}
protocol={'goal':'Replacement-compatible typed T/F/U evidence head for MUZ and math validator','architecture':'Canonical typed-matrix projection and permutation-invariant row adapter plus both frozen native decoder backbones; learned evidence readout','base_parameters':sum(p.numel() for p in model.source.parameters()),'trainable_parameters':sum(p.numel() for p in model.parameters() if p.requires_grad),'train':len(data['train']),'dev':len(data['dev']),'test':len(data['test']),'test_scope':'Existing historical domain datasets, not a blind general-conversation test','base_sha256':hashlib.sha256(basepath.read_bytes()).hexdigest(),'dataset_sha256':hashlib.sha256(dataset.read_bytes()).hexdigest(),'max_steps':1200,'max_seconds':600,'deployed':False}
(O/'protocol.json').write_text(json.dumps(protocol,indent=2),encoding='utf-8');print(json.dumps(protocol),flush=True)
opt=torch.optim.AdamW([p for p in model.parameters() if p.requires_grad],lr=.001,weight_decay=.001)
best=-1;bestloss=float('inf');selected=0;beststate=None;history=[];start=time.monotonic()
for step in range(1,1201):
    model.train();x,p,y=batch(rng.choices(data['train'],k=32));v=F.cross_entropy(model(x,p)['evidence_logits'],y)
    opt.zero_grad(set_to_none=True);v.backward();torch.nn.utils.clip_grad_norm_(model.parameters(),1,error_if_nonfinite=True);opt.step()
    if step%100==0:
        dev=evaluate(data['dev']);entry={'step':step,'dev':dev,'seconds':round(time.monotonic()-start,1)};history.append(entry);print(json.dumps(entry),flush=True)
        if dev['correct']>best or (dev['correct']==best and dev['nll']<bestloss):
            best=dev['correct'];bestloss=dev['nll'];selected=step;beststate={k:v.clone() for k,v in model.state_dict().items() if not k.startswith('source.')}
            torch.save({'weights':beststate,'step':step},O/'head-best.pt')
        if (best==dev['total'] and step>=300) or time.monotonic()-start>600:break
state=model.state_dict();state.update(beststate);model.load_state_dict(state)
test=evaluate(data['test'])
checkpoint={'format':'tsi_dual_task_matrix_v2','base_checkpoint':base,'weights':model.state_dict(),'step':selected}
torch.save(checkpoint,O/'candidate.pt')
report={'protocol':protocol,'selected_step':selected,'steps':step,'dev':evaluate(data['dev']),'test':test,'history':history,'source_weights_unchanged':all(torch.equal(v,base['weights'][k]) for k,v in model.source.state_dict().items()),'qualification_pending':True,'deployed':False,'parameters':sum(p.numel() for p in model.parameters()),'checkpoint_bytes':(O/'candidate.pt').stat().st_size}
(O/'report.json').write_text(json.dumps(report,indent=2),encoding='utf-8');print(json.dumps({k:v for k,v in report.items() if k not in ('history','protocol')}),flush=True)

