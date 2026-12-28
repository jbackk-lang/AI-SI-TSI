from pathlib import Path
import sys,json,random,time,copy,hashlib
import torch
from torch.nn import functional as F
W=Path(__file__).resolve().parent
sys.path.insert(0,(str(__import__('pathlib').Path(__file__).resolve().parents[1] / 'tsi_general')))
from joint_core import restore_joint
from dialogue_readout import DialogueReadout,hidden,answer
torch.set_num_threads(2);torch.manual_seed(202610212);rng=random.Random(202610212)
O=W/'open-dialogue-2026-10-21';R=O/'causal-readout-v1';R.mkdir(exist_ok=True)
if (R/'protocol.json').exists():raise RuntimeError('Preserve run')
cp=torch.load(W/'joint-rehearsal-protected-v1/candidate.pt',weights_only=True,map_location='cpu');model=restore_joint(cp)
for p in model.parameters():p.requires_grad_(False)
model.eval();tok=model._tokenizer
bos,user,assistant,eos=[tok.token_to_id(s) for s in ('[BOS]','[USER]','[ASSISTANT]','[EOS]')]
d=json.loads((O/'curated.json').read_text(encoding='utf-8'))
readout=DialogueReadout(model.config['width'],model.config['vocab'],model.cores[1].base.output.weight)
def cache(rows):
    result=[]
    for r in rows:
        prefix=[bos,user]+tok.encode(r['prompt']).ids+[assistant]
        target=tok.encode(r['answer']).ids+[eos];ids=prefix+target
        if len(ids)>model.config['context']:raise ValueError('Context overflow')
        x=torch.tensor([ids[:-1]]);g=torch.zeros_like(x)
        h=hidden(model,x,torch.tensor([len(prefix)]),g).detach().clone()[0]
        y=torch.tensor([-100]*(len(prefix)-1)+target)
        result.append((h,y))
    return result
cached={s:cache(rs) for s,rs in d.items()}
def loss(rows):
    n=max(len(y) for h,y in rows);x=torch.zeros(len(rows),n,model.config['width']);y=torch.full((len(rows),n),-100,dtype=torch.long)
    for i,(h,t) in enumerate(rows):x[i,:len(t)]=h;y[i,:len(t)]=t
    return F.cross_entropy(readout(x).flatten(0,1),y.flatten(),ignore_index=-100)
@torch.inference_mode()
def assess(split):
    readout.eval();rows=cached[split]
    return sum(float(loss(rows[i:i+4]))*len(rows[i:i+4]) for i in range(0,len(rows),4))/len(rows)
protocol={'architecture':'two causal transformer blocks and vocabulary readout on the frozen shared dual-core representation','shared_core_weights_frozen':True,'training_rows':len(d['train']),'dev_rows':len(d['dev']),'test_rows':len(d['test']),'trainable_parameters':sum(p.numel() for p in readout.parameters()),'selection':'development NLL; final dialogue outputs inspected separately','test_used_for_selection':False,'max_steps':1000,'max_seconds':360,'deployed':False}
(R/'protocol.json').write_text(json.dumps(protocol,indent=2),encoding='utf-8');print(json.dumps(protocol),flush=True)
baseline={s:assess(s) for s in ('dev','test')}
optimizer=torch.optim.AdamW(readout.parameters(),lr=.0003,weight_decay=.01)
best=baseline['dev'];beststate=copy.deepcopy(readout.state_dict());selected=0;history=[];start=time.monotonic()
for step in range(1,1001):
    readout.train();value=loss(rng.choices(cached['train'],k=6))
    if not torch.isfinite(value):raise RuntimeError('Nonfinite loss')
    optimizer.zero_grad(set_to_none=True);value.backward();torch.nn.utils.clip_grad_norm_(readout.parameters(),1);optimizer.step()
    if step%100==0:
        dev=assess('dev');row={'step':step,'dev_nll':dev,'seconds':round(time.monotonic()-start,1)};history.append(row);print(json.dumps(row),flush=True)
        if dev<best:best=dev;selected=step;beststate=copy.deepcopy(readout.state_dict())
        if time.monotonic()-start>360:break
readout.load_state_dict(beststate);readout.eval()
torch.save({'format':'tsi_causal_dialogue_readout_v1','weights':readout.state_dict(),'width':model.config['width'],'vocab':model.config['vocab'],'source_checkpoint_sha256':hashlib.sha256((W/'joint-rehearsal-protected-v1/candidate.pt').read_bytes()).hexdigest(),'step':selected},R/'candidate.pt')
after={s:assess(s) for s in ('dev','test')}
outputs=[]
for i,r in enumerate(d['test']):
    outputs.append({**r,'generated':answer(model,readout,r['prompt'],110)})
    (R/'outputs.json').write_text(json.dumps(outputs,ensure_ascii=False,indent=2),encoding='utf-8');print(json.dumps({'generated':i+1}),flush=True)
report={'protocol':protocol,'baseline':baseline,'after':after,'selected_step':selected,'steps':step,'history':history,'outputs':outputs,'deployed':False,'core_weights_unchanged':all(torch.equal(v,cp['weights'][k]) for k,v in model.state_dict().items())}
(R/'report.json').write_text(json.dumps(report,ensure_ascii=False,indent=2),encoding='utf-8');print(json.dumps({'after':after,'selected':selected,'core_weights_unchanged':report['core_weights_unchanged']}),flush=True)
