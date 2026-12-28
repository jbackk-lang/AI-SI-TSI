"""Controlled neural repair: stable formal layout and protected-gradient learning.

Old lessons constrain weight updates, not inference answers. All neural weights
remain trainable. No evaluation example is fed to the optimizer.
"""
import hashlib,itertools,json,time
from pathlib import Path
import torch
from torch.nn import functional as F
from tsi_clean_core import CleanTSI,BOS,EOS,SEP,PAD,encode
from tsi_clean_curriculum import binary_truth,build_binary_curriculum

torch.set_num_threads(2);torch.manual_seed(271028)
W=Path(__file__).resolve().parent;R=W/'tsi-binding-repair-20261027-r1';R.mkdir(exist_ok=False)
source=W/'tsi-school-separators-and-20261027-r1/passed-foundation.pt'
ck=torch.load(source,map_location='cpu',weights_only=True)
model=CleanTSI(**{**ck['config'],'logic_layout':True});model.load_state_dict(ck['weights'],strict=True);model.eval()
params=list(model.parameters())
assert all(p.requires_grad for p in params) and not list(model.rules.parameters())

def write(name,value):(R/name).write_text(json.dumps(value,ensure_ascii=False,indent=2),encoding='utf-8')
def log(value):
    with (R/'progress.log').open('a',encoding='utf-8') as f:f.write(json.dumps(value)+'\n')
    print(json.dumps(value),flush=True)
def rows_for(op,mode='binary'):
    values='TFU' if mode=='ternary' else 'TF'
    pairs=[(a,None) for a in values] if op in ('BUF','NOT') else itertools.product(values,repeat=2)
    return [dict(text=f'LOGIC {mode} {op} {a}'+(' '+b if b else ''),
        answer=a if op=='BUF' else binary_truth(op,a,b)) for a,b in pairs]
old=rows_for('BUF','ternary')+rows_for('BUF')+rows_for('NOT')+rows_for('AND')
new=rows_for('OR')
data=build_binary_curriculum('or')
assert not ({r['text'] for r in old+new}&{r['text'] for r in data['dev']+data['held']})
def pack(rows):
    ss=[[BOS]+model.source_tokens(r['text'])+[SEP] for r in rows]
    src=torch.full((len(rows),max(map(len,ss))),PAD,dtype=torch.long)
    answers=torch.tensor([encode(r['answer'])[0] for r in rows])
    prefix=torch.stack((torch.full_like(answers,BOS),answers),1)
    targets=torch.stack((answers,torch.full_like(answers,EOS)),1)
    for i,s in enumerate(ss):src[i,:len(s)]=torch.tensor(s)
    return src,prefix,targets
old_pack=pack(old);new_pack=pack(new)
def loss_for(batch):
    src,prefix,targets=batch;logits=model(src,prefix)
    return F.cross_entropy(logits.transpose(1,2),targets),logits,targets
def flat_grad(loss):
    gs=torch.autograd.grad(loss,params,allow_unused=True)
    return torch.cat([(torch.zeros_like(p) if g is None else g).reshape(-1) for p,g in zip(params,gs)])
def assign(vector):
    offset=0
    with torch.no_grad():
        for p in params:
            n=p.numel();p.copy_(vector[offset:offset+n].view_as(p));offset+=n
def weights():return torch.cat([p.detach().reshape(-1) for p in params]).clone()
@torch.no_grad()
def score(batch):
    loss,logits,targets=loss_for(batch)
    return float(loss),int((logits.argmax(-1)==targets).all(1).sum())
@torch.no_grad()
def assess(rows):
    outputs=[]
    for row in rows:
        out=model.generate_raw(row['text'],max_tokens=4)
        outputs.append(dict(input=row['text'],expected=row['answer'],chosen=out['text'],
            correct=out['text']==row['answer'] and out['termination']=='model_eos'))
    return dict(correct=sum(r['correct'] for r in outputs),total=len(outputs),outputs=outputs)

write('protocol.json',dict(source_sha256=hashlib.sha256(source.read_bytes()).hexdigest(),
    parameters=sum(p.numel() for p in params),all_neural_parameters_trainable=True,
    exact_rules_unchanged=True,input_layout='whitespace only for explicit LOGIC commands',
    old_training_cases=len(old),new_training_cases=len(new),
    gradient_projection='new update projected away from a negative dot product with old-lesson gradient',
    actual_step_check='old training predictions must remain correct; rejected step is reduced',
    evaluation_answers_used_for_training=False,production_changed=False))
before_old=score(old_pack);before_new=score(new_pack)
assert before_old[1]==len(old)
log(dict(phase='baseline',old_correct=before_old[1],old_total=len(old),new_correct=before_new[1],new_total=len(new)))
start=time.monotonic();passed=False;rejected=0
for step in range(1,161):
    if (W/'STOP_CIAGLEGO_TRENINGU_TSI').exists() or (R/'STOP').exists():break
    previous=weights()
    old_loss,_,_=loss_for(old_pack);g_old=flat_grad(old_loss)
    new_loss,_,_=loss_for(new_pack);g_new=flat_grad(new_loss)
    dot=float(g_new@g_old);norm=float(g_old@g_old)
    projected=dot<0 and norm>1e-16
    if projected:g_new=g_new-(dot/norm)*g_old
    gradient=g_new+.2*g_old
    gradient=gradient/gradient.norm().clamp_min(1.)
    accepted=False;rate=.005
    for attempt in range(10):
        assign(previous-rate*gradient)
        old_after,old_correct=score(old_pack)
        new_after,new_correct=score(new_pack)
        if old_correct==len(old) and new_after<=float(new_loss.detach())+1e-6:
            accepted=True;break
        rate*=.5;rejected+=1
    if not accepted:assign(previous)
    if step%5==0 or new_correct==len(new):
        log(dict(phase='repair',step=step,projected=projected,gradient_dot=dot,
            old_correct=old_correct,old_total=len(old),new_correct=new_correct,new_total=len(new),
            old_loss=old_after,new_loss=new_after,accepted=accepted,learning_rate=rate,
            rejected_updates=rejected,seconds=round(time.monotonic()-start,1)))
    if accepted and new_correct==len(new):
        dev=assess(data['dev']);held=assess(data['held'])
        write('assessment.json',dict(step=step,dev=dev,held=held))
        if dev['correct']==dev['total'] and held['correct']==held['total']:
            passed=True;break
    if time.monotonic()-start>1200:break
torch.save(dict(format='tsi_clean_core_v1',config=model.config,weights=model.state_dict(),
    step=step,rule_hashes=model.rules.hashes),R/('passed-foundation.pt' if passed else 'working.pt'))
write('result.json',dict(passed=passed,steps=step,old_training_score=score(old_pack)[1],
    new_training_score=score(new_pack)[1],rejected_updates=rejected,production_changed=False))
log(dict(phase='finished',passed=passed,steps=step))
