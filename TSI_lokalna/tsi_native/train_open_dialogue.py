"""Continue both native decoder backbones on real dialogues with old-task rehearsal."""
from pathlib import Path
import sys,json,random,time,copy,hashlib
import torch
from torch.nn import functional as F
W=Path(__file__).resolve().parent
sys.path.insert(0,(str(__import__('pathlib').Path(__file__).resolve().parents[1] / 'tsi_general')))
from joint_core import restore_joint
from source_spans import SOURCE_PATTERN
O=W/'open-dialogue-2026-10-21';R=O/'run-v2';R.mkdir(exist_ok=True)
if (R/'protocol.json').exists():raise RuntimeError('Do not overwrite run')
torch.set_num_threads(2);torch.manual_seed(20261021);rng=random.Random(20261021)
source=W/'joint-rehearsal-protected-v1/candidate.pt'
cp=torch.load(source,weights_only=True,map_location='cpu');model=restore_joint(cp)
model.joint_gradients=True
tok=model._tokenizer
pad,bos,user,assistant,eos=[tok.token_to_id(s) for s in ('[PAD]','[BOS]','[USER]','[ASSISTANT]','[EOS]')]
d=json.loads((O/'curated.json').read_text(encoding='utf-8'))
old=json.loads((W/'curriculum.json').read_text(encoding='utf-8'))
def pack(r):
    enc=tok.encode(r['prompt']);prefix=[bos,user]+enc.ids+[assistant]
    target=tok.encode(r['answer']).ids+[eos];seq=prefix+target
    if len(seq)>model.config['context']:return None
    g=[0]*(len(seq)-1)
    for m in SOURCE_PATTERN.finditer(r['prompt']):
        for i,(a,z) in enumerate(enc.offsets):
            if z>m.start(2) and a<m.end(2):g[i+1]=int(m[1])
    return (seq[:-1],[-100]*(len(prefix)-1)+target,g,len(prefix))
def packed(rows):return [(r,p) for r in rows if (p:=pack(r)) is not None]
train=packed(d['train']);dev=packed(d['dev']);test=packed(d['test'])
replay=packed(old['train']);retention=packed(old.get('retention',old['dev']))[:24]
assert min(len(train),len(dev),len(test))>0
def loss(rows):
    n=max(len(p[0]) for _,p in rows);x=torch.full((len(rows),n),pad,dtype=torch.long);y=torch.full_like(x,-100);g=torch.zeros_like(x);prefix=[]
    for i,(_,p) in enumerate(rows):
        x[i,:len(p[0])]=torch.tensor(p[0]);y[i,:len(p[1])]=torch.tensor(p[1]);g[i,:len(p[2])]=torch.tensor(p[2]);prefix.append(p[3])
    lp,_=model(x,torch.tensor(prefix),g)
    return F.nll_loss(lp.flatten(0,1),y.flatten(),ignore_index=-100)
@torch.inference_mode()
def assess(rows):
    model.eval();return sum(float(loss(rows[i:i+2]))*len(rows[i:i+2]) for i in range(0,len(rows),2))/len(rows)
@torch.inference_mode()
def answers(rows):
    model.eval();result=[]
    for r,_ in rows:
        a=model.answer(r['prompt'],max_new_tokens=90)
        result.append({**r,**a})
    return result
baseline={'dev_nll':assess(dev),'retention_nll':assess(retention),'test_nll':assess(test)}
baseline_outputs=answers(test[:6])
(R/'baseline.json').write_text(json.dumps({'metrics':baseline,'outputs':baseline_outputs},ensure_ascii=False,indent=2),encoding='utf-8')
# Train both generator backbones and the fusion strength; preserve source/definition heads.
for name,p in model.named_parameters():p.requires_grad_(name.startswith(('cores.0.base.','cores.1.base.')) or name=='sync_logit')
params=[p for p in model.parameters() if p.requires_grad]
protocol={'source_sha256':hashlib.sha256(source.read_bytes()).hexdigest(),'train':len(train),'dev':len(dev),'test':len(test),'replay':len(replay),'trainable_parameters':sum(p.numel() for p in params),'baseline':baseline,'max_steps':240,'max_training_seconds':420,'selection':'development NLL improvement with retention NLL <= baseline * 1.10','test_used_for_selection':False,'deployed':False,'rehearsal_ratio':'2 real dialogue examples + 2 old examples per step','learning_rate':0.00002}
(R/'protocol.json').write_text(json.dumps(protocol,indent=2),encoding='utf-8');print(json.dumps(protocol),flush=True)
optimizer=torch.optim.AdamW(params,lr=2e-5,weight_decay=.01)
best=baseline['dev_nll'];beststate=copy.deepcopy(model.state_dict());selected=0;history=[];started=time.monotonic()
for step in range(1,241):
    model.train();batch=rng.choices(train,k=2)+rng.choices(replay,k=2)
    value=loss(batch)
    if not torch.isfinite(value):raise RuntimeError('Nonfinite loss')
    optimizer.zero_grad(set_to_none=True);value.backward();torch.nn.utils.clip_grad_norm_(params,1);optimizer.step()
    if step%20==0:
        dl=assess(dev);rl=assess(retention);entry={'step':step,'dev_nll':dl,'retention_nll':rl,'seconds':round(time.monotonic()-started,1)};history.append(entry)
        if dl<best and rl<=baseline['retention_nll']*1.10:
            best=dl;selected=step;beststate=copy.deepcopy(model.state_dict())
            torch.save(model.checkpoint(cp,selected),R/'best.pt')
        (R/'history.json').write_text(json.dumps(history,indent=2),encoding='utf-8');print(json.dumps(entry),flush=True)
        if rl>baseline['retention_nll']*1.35 or time.monotonic()-started>420:break
model.load_state_dict(beststate);model.eval();torch.save(model.checkpoint(cp,selected),R/'candidate.pt')
after={'dev_nll':assess(dev),'retention_nll':assess(retention),'test_nll':assess(test)}
outputs=answers(test[:6]);report={'protocol':protocol,'after':after,'selected_step':selected,'steps':step,'history':history,'baseline_outputs':baseline_outputs,'outputs':outputs,'deployed':False,'accepted_for_further_evaluation':selected>0,'limits':'NLL measures prediction of reference answers, not conversational correctness. Outputs require inspection and full regression before deployment.','checkpoint_sha256':hashlib.sha256((R/'candidate.pt').read_bytes()).hexdigest()}
(R/'report.json').write_text(json.dumps(report,ensure_ascii=False,indent=2),encoding='utf-8');print(json.dumps({'after':after,'selected_step':selected,'report':str(R/'report.json')}),flush=True)
