"""Bounded joint adaptation: select literal roles from natural integral requests."""
import json, os, random, time, faulthandler, sys
from pathlib import Path
import torch
from torch.nn import functional as F
from tsi_rebuild_20261028.core import TSIRebuilt, EOS
from tsi_rebuild_20261028.snapshots import SnapshotQueue, _json
from tsi_rebuild_20261028.learning_head import head_run, advance
from tsi_rebuild_20261028.optimizer_state import restore_optimizer
from tsi_rebuild_20261028.fields import pack, random_rows
from tsi_rebuild_20261028.train_fields import assess as assess_fields
from tsi_rebuild_20261028.train import dataset, pack as pack_copy, assess as assess_copy
from tsi_rebuild_20261028.train_plan import lesson, assess as assess_plan
from tsi_rebuild_20261028.plan_decoder import pack as pack_plan
from tsi_rebuild_20261028.retention import token_anchor
from mandatory_logic_runtime import MandatoryLogic

BASE=Path(__file__).parent/'tsi_rebuild_20261028'/'runs'
RUN='request-spans-8m-20261029-3'
RESUME='--resume' in sys.argv
STEPS=60
SECONDS=480
EXTRA_REPLAY=None
FIELD_HINT_START=0.
FIELD_HINT_END=0.
EARLY_STOP_WEIGHT=0.
BASE_LR=.00003

def rows(rng, count, held=False):
    result=[]
    for i in range(count):
        expr=rng.choice(('x^3','2*x','sin(x)') if held else ('x^2','x','cos(x)'))
        lower=str(rng.choice((4,6,8)) if held else rng.choice((0,1,2)))
        upper=str(rng.choice((9,11,13)) if held else rng.choice((3,5,7)))
        values={'wzor':expr,'dolna':lower,'gorna':upper}
        # Assemble offsets from teacher-known operands, never search ambiguously
        # for a digit that could also occur inside the expression.
        order=('wzor','dolna','gorna') if rng.randrange(2) else ('dolna','gorna','wzor')
        if order[0]=='wzor': parts=[('Oblicz całkę z ',None),(expr,'wzor'),(' od ',None),(lower,'dolna'),(' do ',None),(upper,'gorna')]
        else: parts=[('Oblicz całkę od ',None),(lower,'dolna'),(' do ',None),(upper,'gorna'),(' z ',None),(expr,'wzor')]
        text=''; starts={}
        for value,key in parts:
            if key: starts[key]=len(text.encode())+1
            text+=value
        key=('wzor','dolna','gorna')[i%3]
        text+='?'+key+'='
        row=dict(text=text,answer=values[key],start=starts[key],requested=key)
        assert text.encode()[row['start']-1:row['start']-1+len(row['answer'].encode())].decode()==row['answer']
        result.append(row)
    return result

@torch.no_grad()
def assess(model, cases):
    model.eval(); started=time.monotonic()
    out=model.generate_many([r['text'] for r in cases],max_tokens=12,task='field')
    answers=[dict(input=r['text'],expected=r['answer'],requested=r['requested'],**o,exact=o['text']==r['answer'] and o['termination']=='model_eos') for r,o in zip(cases,out)]
    return dict(exact=sum(r['exact'] for r in answers),total=len(answers),outputs=answers,seconds=time.monotonic()-started)

def main():
    faulthandler.dump_traceback_later(90, repeat=True)
    root=BASE/RUN;root.mkdir(exist_ok=RESUME)
    lock=root/'training.lock';lock.write_text(str(os.getpid()))
    try: train(root)
    except BaseException as exc:
        _json(root/'status.json',dict(state='failed',pid=None,error=repr(exc)));raise
    finally:lock.unlink(missing_ok=True)

def train(root):
    torch.set_num_threads(2);device=torch.device('cuda' if torch.cuda.is_available() else 'cpu')
    lineage_head=head_run()
    parent_run=RUN if RESUME else lineage_head
    parent=SnapshotQueue(BASE/parent_run/'snapshots').load()
    lineage_parent=lineage_head
    if RESUME:
        lineage_parent=parent.get('lineage_parent') or SnapshotQueue(root/'snapshots').load('best').get('stage_parent')
        if lineage_head not in (RUN,lineage_parent):raise RuntimeError('Refusing to resume older weights after the learning head advanced elsewhere')
    model=TSIRebuilt(**parent['config']);model.load_state_dict(parent['weights']);model.to(device)
    teacher=TSIRebuilt(**parent['config']);teacher.load_state_dict(parent['weights']);teacher.to(device).eval().requires_grad_(False)
    optimizer=restore_optimizer(model,parent['optimizer'])
    for g in optimizer.param_groups:
        names=g['parameter_names']
        g['lr']=.0003 if all(n.startswith(('field_query.','field_key.')) for n in names) else BASE_LR
    rng=random.Random();rng.setstate(parent['python_rng']);torch.set_rng_state(parent['torch_rng'])
    if device.type=='cuda' and parent.get('cuda_rng'):torch.cuda.set_rng_state_all(parent['cuda_rng'])
    logic=MandatoryLogic();queue=SnapshotQueue(root/'snapshots');data=dataset()
    stage_progress=parent.get('curriculum_step',0) if RESUME else 0
    if RESUME and not stage_progress:
        stage_progress=max(0,parent['step']-queue.load('best')['step'])
    field_targets=None;field_hint=0.
    if FIELD_HINT_START or FIELD_HINT_END:
        original_start=model._field_start
        def supervised_start(memory,padding,source):
            raw=original_start(memory,padding,source);model.raw_field_start=raw
            if field_targets is None:return raw
            known=raw.new_zeros(raw.shape).scatter(1,field_targets[:,None],1.)
            return (1-field_hint)*raw+field_hint*known
        model._field_start=supervised_start
    validation=rows(random.Random(29101),18,True)
    familiar=rows(random.Random(29102),18)
    fields=random_rows(random.Random(81129),24)
    plans=[lesson(random.Random(8129+i),True,i%2==1) for i in range(4)]
    def retention():
        model.eval()
        return dict(copy=assess_copy(model,data['test']),fields=assess_fields(model,fields),plan=assess_plan(model,plans,0),logic_verified=logic.verify())
    started=time.monotonic();completed=0
    _json(root/'status.json',dict(state='baseline',pid=os.getpid(),device=str(device)))
    before=dict(novel=assess(model,validation),familiar=assess(model,familiar),retained=retention())
    _json(root/(f"baseline-resume-{parent['step']}.json" if RESUME else 'baseline.json'),before)
    _json(root/'startup.json',dict(baseline_seconds=time.monotonic()-started))
    started=time.monotonic()
    print(json.dumps(dict(event='baseline',novel=before['novel']['exact'],familiar=before['familiar']['exact'],retained={k:v['exact'] for k,v in before['retained'].items() if isinstance(v,dict)})),flush=True)
    def save():
        queue.save({**parent,'config':model.config,'weights':model.state_dict(),'optimizer':optimizer.state_dict(),
            'step':parent['step']+completed,'python_rng':rng.getstate(),'torch_rng':torch.get_rng_state(),
            'cuda_rng':torch.cuda.get_rng_state_all() if device.type=='cuda' else [],'stage_parent':parent_run,
            'curriculum_step':stage_progress+completed,'lineage_parent':lineage_parent},parent['step']+completed)
    save()
    for step in range(1,STEPS+1):
        if (root/'STOP').exists() or time.monotonic()-started>SECONDS:break
        current=rows(rng,6);oldrows=random_rows(rng,4)
        if EXTRA_REPLAY is not None:current+=EXTRA_REPLAY(rng)
        with (root/'lessons.jsonl').open('a',encoding='utf-8') as f:f.write(json.dumps(dict(step=step,rows=current),ensure_ascii=False)+'\n')
        model.train();optimizer.zero_grad(set_to_none=True)
        field_targets=torch.tensor([r['start'] for r in current],device=device)
        field_hint=FIELD_HINT_START+(FIELD_HINT_END-FIELD_HINT_START)*min(1.,(stage_progress+step)/max(1,min(STEPS,60)))
        s,p,t,pos=pack(current,device);lp,att,gate=model(s,p,task='field')
        nll=F.nll_loss(lp.transpose(1,2),t,ignore_index=-100)
        start=torch.tensor([r['start'] for r in current],device=device)
        predicted=model.raw_field_start if FIELD_HINT_START or FIELD_HINT_END else model.last_field_start
        selection=-predicted.gather(1,start[:,None]).clamp_min(1e-12).log().mean()
        valid=pos!=-100;alignment=-att.gather(-1,pos.clamp_min(0)[...,None]).squeeze(-1)[valid].clamp_min(1e-12).log().mean()
        mask=t!=-100;boundary=F.binary_cross_entropy(gate.squeeze(-1)[mask],(t!=EOS).float()[mask])
        early=lp.sum()*0
        if EARLY_STOP_WEIGHT:
            eos_probability=lp[:,:,EOS].exp().clamp(1e-7,1-1e-7)
            spaces=t==36
            if spaces.any():early=-torch.log1p(-eos_probability[spaces]).mean()
            early=early-lp[:,:,EOS][t==EOS].mean()
        field_targets=None
        s,p,t,_=pack(oldrows,device);oldlp,_,_=model(s,p,task='field')
        with torch.no_grad():anchorlp,_,_=teacher(s,p,task='field')
        replay=F.nll_loss(oldlp.transpose(1,2),t,ignore_index=-100)+token_anchor(oldlp,anchorlp,t!=-100)
        s,p,t,_=pack_copy(rng.sample(data['train'],4),device);clp,_,_=model(s,p)
        replay=replay+F.nll_loss(clp.transpose(1,2),t,ignore_index=-100)
        cases=[lesson(rng,False,i%2==0) for i in range(2)]
        s,p,t,positions,ops=pack_plan([r['prepared'] for r in cases],device)
        plp,_,_=model.forward_plan(s,p,positions,ops,hint_strength=0.)
        replay=replay+F.nll_loss(plp.transpose(1,2),t,ignore_index=-100)
        loss=nll+.3*selection+.2*alignment+.1*boundary+replay+EARLY_STOP_WEIGHT*early
        loss.backward()
        if step==1:
            gradients={name:sum(float(p.grad.norm()) for n,p in model.named_parameters() if n.startswith(prefix) and p.grad is not None) for name,prefix in [('encoder','encoder.'),('decoder','decoder.'),('TIMDR','timdr.'),('selector','field_'),('output','output.'),('plan','plan_')]}
            _json(root/'gradients.json',gradients)
            if not all(gradients.values()):raise RuntimeError('Missing joint gradient: '+str(gradients))
        torch.nn.utils.clip_grad_norm_(model.parameters(),1.,error_if_nonfinite=True);optimizer.step();completed=step
        if step%10==0:
            check=assess(model,validation);ret=retention();save()
            event=dict(step=step,loss=float(loss.detach()),novel=check['exact'],total=check['total'],field_hint_training_only=field_hint,early_stop_loss=float(early.detach()),seconds=round(time.monotonic()-started,2),retained={k:v['exact'] for k,v in ret.items() if isinstance(v,dict)})
            _json(root/'sample.json',check);_json(root/'status.json',dict(state='training',pid=os.getpid(),**event));print(json.dumps(event),flush=True)
            if any(ret[k]['exact']<before['retained'][k]['exact']-2 for k in ('copy','fields','plan')):break
    save();after=dict(novel=assess(model,validation),familiar=assess(model,familiar),retained=retention(),updates=completed,seconds=round(time.monotonic()-started,2),parent_run=parent_run)
    _json(root/'assessment.json',after)
    if completed:advance(RUN,lineage_head)
    _json(root/'status.json',dict(state='finished',pid=None,updates=completed,step=parent['step']+completed))
    print(json.dumps(dict(event='finished',updates=completed,novel=after['novel']['exact'],familiar=after['familiar']['exact'],retained={k:v['exact'] for k,v in after['retained'].items() if isinstance(v,dict)})),flush=True)

if __name__=='__main__':main()
